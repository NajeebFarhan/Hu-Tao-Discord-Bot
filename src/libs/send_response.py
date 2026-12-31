from discord.ext import commands

from libs.carousel import CarouselView
from libs.smart_chunk import smart_chunk

async def send_response(
    ctx: commands.Context,
    answer: str
) -> None:
    """Send an AI response, using pagination when necessary."""

    answer = (answer or "").strip()

    # If the answer is empty, send a default message
    if not answer:
        await ctx.reply(
            "I couldn't generate a response. Try again!",
            mention_author=False
        )
        return

    message_parts = smart_chunk(answer)

    # If there are no message parts after chunking, send a default message
    if not message_parts:
        await ctx.reply(
            "I couldn't generate a response. Try again!",
            mention_author=False
        )
        return

    if len(message_parts) == 1:
        await ctx.reply(
            message_parts[0],
            mention_author=False
        )
        return

    # If the answer is too long, use a carousel view to display it in multiple messages
    view = CarouselView(message_parts, ctx.author.id)
    view.prev_button.disabled = True

    await ctx.reply(
        content=f"{message_parts[0]}\n\n-# Page 1/{len(message_parts)}",
        view=view,
        mention_author=False
    )