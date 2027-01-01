import asyncio

from discord.ext import commands

import discord
from discord import app_commands

from agent.libs.chatbot_answer import chatbot_answer
from libs.logger import log_command_error
from libs.send_response import send_response


# Configuration
MAX_CONCURRENT_REQUESTS = 2

# Limit simultaneous LLM requests.
llm_semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)


async def get_reference(ctx: commands.Context) -> discord.Message | None:
    """Retrieve the message being replied to, if available."""

    reference = ctx.message.reference

    if not reference or not reference.message_id:
        return None

    # Discord may already have resolved the referenced message.
    if isinstance(reference.resolved, discord.Message):
        return reference.resolved

    try:
        return await ctx.channel.fetch_message(reference.message_id)

    except (discord.NotFound, discord.Forbidden, discord.HTTPException):
        return None

        

@commands.command()
async def chat(ctx: commands.Context, attachments: commands.Greedy[discord.Attachment]) -> None:
    # if int(os.environ["OWNER_ID"]) != ctx.author.id:
    #     await ctx.reply("Sorry, this command is temporary unavailable.", mention_author=False)
    #     return
    
    text = ctx.message.content.removeprefix((ctx.prefix or "") + "chat")
    
    # Check if the command is a reply to another message
    ref_message = await get_reference(ctx)

    # If the command is a reply, append the referenced message's content and attachments to the current context. 
    if ref_message:
        if ref_message.content:
            text = f"{text}\n\n{ref_message.content}"

        attachments.extend(ref_message.attachments)

    # If there's no text and no attachments, prompt the user for input.
    if not text.strip() and not attachments:
        await ctx.reply(
            "What would you like to talk about?",
            mention_author=False
        )
        return

    try:
        async with ctx.typing():
            
             # Prevent too many simultaneous LLM requests.
            async with llm_semaphore:

                answer = await asyncio.to_thread(
                    chatbot_answer,
                    text,
                    ctx.author.id,
                    attachments
                )
             
        await send_response(ctx, answer)
        
    except discord.Forbidden:
        await ctx.reply(
            "I don't have permission to respond here.",
            mention_author=False
        )

    except discord.HTTPException as e:
        log_command_error(ctx, e)

    except Exception as e:
        log_command_error(ctx, e)

        await ctx.reply(
            "Something went wrong while processing your request.",
            mention_author=False
        )
        
        
@app_commands.command(
    name="chat",
    description="Chat with Hu Tao using a text prompt."
)
@app_commands.describe(
    prompt="What would you like to talk about?"
)
async def chat_slash(
    interaction: discord.Interaction,
    prompt: str
) -> None:
    """Text-only slash command for chatting with Hu Tao."""

    # Defer the response because LLM inference can take time.
    await interaction.response.defer(thinking=True)

    # Create a Context so the existing send_response helper can be reused.
    ctx = commands.Context.from_interaction(interaction)

    try:
        async with llm_semaphore:

            answer = await asyncio.to_thread(
                chatbot_answer,
                prompt,
                interaction.user.id,
                []
            )

        await send_response(ctx, answer)

    except Exception as e:
        log_command_error(ctx, e)

        await interaction.followup.send(
            "Something went wrong while processing your request.",
            ephemeral=True
        )
