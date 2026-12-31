import asyncio

from discord.ext import commands

import discord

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
    
    if not text:
        return
    
    # Get the message being replied to, if any
    ref_message = await get_reference(ctx)
    
    # If there is a referenced message, append its content and attachments to the current message's content and attachments
    if ref_message:
        if ref_message.content:
            text = f"{text}\n\n{ref_message.content}"
        
        attachments.extend(ref_message.attachments)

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