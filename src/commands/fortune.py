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
    max_messages: int = 20,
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


def get_previous_messages(member_id: int) -> list[str]:

    history = show_history(member_id)

    messages = [
        msg.content
        for msg in history
        if isinstance(msg, HumanMessage)
        and isinstance(msg.content, str)
        and msg.content.strip()
    ]

    return messages[-15:]


@commands.hybrid_command(
    name="fortune",
    description="Let Hu Tao reveal your fortune!"
)
async def fortune(
    ctx: commands.Context,
    member: discord.Member | None = None
) -> None:

    if member is None:
        member = ctx.author

    if member.bot:
        await ctx.reply(
            "Even I cannot read the future of another bot!",
            mention_author=False
        )
        return

    try:
        async with ctx.typing():

            # Retrieve the target's previous conversations with Hu Tao.
            previous_messages = await asyncio.to_thread(
                get_previous_messages,
                member.id
            )

            # Retrieve the target's recent messages in this channel.
            channel_messages = await get_member_messages(
                ctx.channel,
                member
            )

            # Analyse the target's profile picture.
            try:
                avatar_description = await asyncio.to_thread(
                    describe_profile_picture,
                    member,
                    ctx.author.id
                )
            except Exception:
                avatar_description = "Profile picture unavailable."

            prompt = f"""
You are Hu Tao, a mysterious but cheerful fortune teller.

Your task is to create an entertaining and personalised fortune
reading for the following Discord user.

Target: {member.display_name}

Profile picture description:
{avatar_description}

Recent messages in this Discord channel:
{channel_messages}

Previous conversations with Hu Tao:
{previous_messages}

Instructions:

- Create a creative, entertaining and personalised fortune reading.
- Use the user's messages to identify interests, habits, recurring
  topics, personality expressed through their words, and patterns.
- Use the profile picture's visual aesthetic as additional inspiration.
- Never assume the profile picture depicts the actual user.
- Connect observations from the available information to imaginative
  future possibilities.
- Make the reading feel mysterious, playful and slightly dramatic.
- Include a mixture of positive predictions, amusing possibilities
  and one harmless warning.
- Do not invent personal facts or claim certainty about the future.
- Do not infer sensitive personal characteristics.
- Avoid predictions about death, serious illness, accidents,
  financial ruin or other frightening real-world events.
- Do not present the reading as genuine supernatural knowledge.
- If little information is available, make a creative generic reading.
- Address the target directly.
- Keep the response engaging and relatively short.

Suggested structure:

1. **Your Current Energy** — What their recent activity suggests.
2. **What Awaits You** — A few imaginative predictions.
3. **A Warning from the Spirits** — One funny, harmless warning.
4. **Hu Tao's Final Verdict** — A memorable closing fortune.

Return only the fortune reading.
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
                raise RuntimeError("No final fortune generated.")

            answer = messages[-1].content

            if not isinstance(answer, str) or not answer.strip():
                raise RuntimeError("Empty fortune response.")

        await send_response(ctx, answer)

    except Exception as e:
        log_command_error(ctx, e)

        await ctx.reply(
            "The spirits are currently unavailable. Try again later!",
            mention_author=False
        )