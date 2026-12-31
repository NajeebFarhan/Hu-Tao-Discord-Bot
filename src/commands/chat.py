import asyncio

from discord.ext import commands

import discord

from agent.libs.chatbot_answer import chatbot_answer
from libs.logger import log_command_error
from libs.carousel import CarouselView
from libs.smart_chunk import smart_chunk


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
             
        # Strip leading/trailing whitespace from the answer   
        answer = (answer or "").strip()

        if not answer:
            await ctx.reply(
                "I couldn't generate a response. Try again!",
                mention_author=False
            )
            return
        
        # Split the answer into chunks that fit within Discord's message limit   
        message_parts = smart_chunk(answer)

        if len(message_parts) == 1:
            await ctx.reply(message_parts[0], mention_author=False)

        # If the answer is too long, use a carousel view to display it in multiple messages
        else:
            view = CarouselView(message_parts, ctx.author.id)
            content = f"{message_parts[0]}\n\n-# Page 1/{len(message_parts)}"
            # disable prev initially
            view.prev_button.disabled = True

            await ctx.reply(
                content=content,
                view=view,
                mention_author=False
            )
        
    except Exception as e:
        log_command_error(ctx, e)
        await ctx.reply("Something went wrong", mention_author=False)