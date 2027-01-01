import asyncio
import discord

from discord.ext import commands
from langchain.messages import HumanMessage, AIMessage

from agent.model import stateless_agent
from agent.libs.context_schema import Context
from agent.libs.history import show_history
from agent.libs.profile import describe_profile_picture

from libs.send_response import send_response
from libs.logger import log_command_error


async def get_member_messages(
    channel,
    member: discord.Member,
    limit: int = 100,
    max_messages: int = 15,
) -> list[str]:

    messages = []

    async for message in channel.history(limit=limit):

        if message.author.id != member.id:
            continue

        if message.author.bot or not message.content.strip():
            continue

        messages.append(message.content)

        if len(messages) >= max_messages:
            break

    return list(reversed(messages))


def get_previous_ai_messages(member_id: int) -> list[str]:

    history = show_history(member_id)

    messages = [
        msg.content
        for msg in history
        if isinstance(msg, HumanMessage)
        and isinstance(msg.content, str)
        and msg.content.strip()
    ]

    return messages[-10:]


@commands.hybrid_command(
    name="roast",
    description="Let Hu Tao roast someone!"
)
async def roast(
    ctx: commands.Context,
    member: discord.Member | None = None
) -> None:

    # Default to the command invoker.
    if member is None:
        member = ctx.author

    if member.bot:
        await ctx.reply(
            "I don't roast fellow bots. Pick a human!",
            mention_author=False
        )
        return

    try:
        async with ctx.typing():

            # Retrieve previous AI conversation history.
            previous_messages = await asyncio.to_thread(
                get_previous_ai_messages,
                member.id
            )

            # Retrieve recent Discord channel messages.
            channel_messages = await get_member_messages(
                ctx.channel,
                member
            )
            
            # Describe the member's profile picture.
            try:
                avatar_description = await asyncio.to_thread(
                    describe_profile_picture,
                    member,
                    ctx.author.id
                )
            except Exception:
                avatar_description = "Profile picture unavailable."

            prompt = f"""
You are Hu Tao, and your task is to roast a Discord user.

Target: {member.display_name}

Profile picture description:
{avatar_description}

Previous conversations:
{previous_messages}

Recent Discord messages:
{channel_messages}

Instructions:
- Create a funny, witty and creative roast.
- Use the profile picture as inspiration.
- Reference the user's messages when appropriate.
- Make jokes about the avatar's visual appearance or aesthetic.
- Do not assume the avatar depicts the actual user.
- Do not invent personal information.
- Avoid genuinely hateful, discriminatory or threatening language.
- Keep it playful rather than genuinely hurtful.
- Address the target directly.
- Keep the response relatively short.

If there isn't enough information, create a generic roast.
"""

            result = await asyncio.to_thread(
                stateless_agent.invoke,
                {
                    "messages": [
                        HumanMessage(content=prompt)
                    ]
                },
                context=Context(
                    ctx.author.id,
                    prompt,
                    []
                )
            )

            messages = result.get("messages", [])

            if not messages or not isinstance(messages[-1], AIMessage):
                raise RuntimeError("No final AI response generated.")

            answer = messages[-1].content

            if not isinstance(answer, str) or not answer.strip():
                raise RuntimeError("Empty roast response.")

        await send_response(ctx, answer)

    except Exception as e:
        log_command_error(ctx, e)

        await ctx.reply(
            "My roasting skills seem to be malfunctioning. Try again!",
            mention_author=False
        )
