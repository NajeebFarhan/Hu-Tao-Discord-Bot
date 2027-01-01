
import logging

import discord
from langchain.messages import HumanMessage, AIMessage

from agent.model import stateless_agent
from agent.libs.context_schema import Context
from agent.libs.image_data import image_url_to_data_url


logger = logging.getLogger(__name__)


def describe_profile_picture(
    member: discord.Member | discord.User,
    requester_id: int,
) -> str:
    """
    Analyzes and describes a Discord user's profile picture.

    Uses the stateless agent, so the analysis is not saved
    to the user's persistent conversation history.

    Args:
        member: Discord user whose avatar should be analyzed.
        requester_id: ID of the user requesting the analysis.

    Returns:
        str: A textual description of the profile picture.
    """

    avatar_url = member.display_avatar.url

    prompt = f"""
Describe the profile picture of this Discord user: {member.display_name}.

Focus on:
- Main subject or character.
- Visual appearance and clothing, if visible.
- Colors and artistic style.
- Background and notable objects.
- General visual atmosphere or aesthetic.

Instructions:
- Describe only what is visually observable.
- Do not guess the person's real identity or personal attributes.
- Do not infer sensitive characteristics.
- If it is an anime character, fictional character, or artwork,
  describe the depicted subject rather than assuming it is the user.
- Be descriptive but concise.
- Return only the description, without introductory remarks.
"""

    try:
        image_data = image_url_to_data_url(avatar_url)

        message = HumanMessage(
            content=[
                {
                    "type": "text",
                    "text": prompt,
                },
                {
                    "type": "image_url",
                    "image_url": image_data,
                },
            ]
        )

        result = stateless_agent.invoke(
            {"messages": [message]},
            context=Context(
                requester_id,
                prompt,
                []
            ),
        )

        messages = result.get("messages", [])

        if not messages or not isinstance(messages[-1], AIMessage):
            raise RuntimeError("No valid avatar description generated.")

        answer = messages[-1].content

        if isinstance(answer, str) and answer.strip():
            return answer.strip()

        if isinstance(answer, list):
            description = "\n".join(
                block["text"]
                for block in answer
                if isinstance(block, dict)
                and block.get("type") == "text"
            ).strip()

            if description:
                return description

        raise RuntimeError("Avatar description was empty.")

    except Exception:
        logger.exception(
            "Failed to describe profile picture for user %s",
            member.id,
        )
        raise
