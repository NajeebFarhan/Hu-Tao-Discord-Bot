
import asyncio
import discord

from discord.ext import commands

from agent.libs.chatbot_answer import chatbot_answer
from libs.send_response import send_response
from libs.logger import log_command_error


@commands.hybrid_command(
    name="roast",
    description="Let Hu Tao roast someone!"
)
async def roast(
    ctx: commands.Context,
    member: discord.Member | None = None
) -> None:
    """
    Generates a playful roast targeting a Discord member.

    If no member is specified, the command invoker is roasted.
    Supports both prefix and slash commands.
    """

    # Default to the command invoker.
    if member is None or member.id == ctx.author.id:
        member = ctx.author

    # Prevent roasting bots.
    if member.bot:
        await ctx.reply(
            "I don't roast fellow bots. Pick a human!",
            mention_author=False
        )
        return

    prompt = (
        f"Roast this Discord user: {member.display_name}.\n"
        "Create a funny, playful and creative roast.\n"
        "Keep it lighthearted, witty and entertaining.\n"
        "Do not use genuinely hateful, discriminatory or threatening language.\n"
        "Do not invent personal information about the user.\n"
        "Address the user directly in your roast.\n"
        "Keep your response relatively short."
    )

    try:
        async with ctx.typing():

            answer = await asyncio.to_thread(
                chatbot_answer,
                prompt,
                f"{ctx.author.id}:roast",
                []
            )

        await send_response(ctx, answer)

    # except Exception as e:
    #     log_command_error(ctx, e)

    #     await ctx.reply(
    #         "My roasting skills seem to be malfunctioning. Try again!",
    #         mention_author=False
    #     )
    except Exception:
        import traceback

        print("\n========== ROAST COMMAND ERROR ==========")
        traceback.print_exc()
        print("=========================================\n")

        await ctx.reply(
            "My roasting skills seem to be malfunctioning. Try again!",
            mention_author=False
        )
