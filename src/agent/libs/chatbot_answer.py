# from collections.abc import Sequence

# from discord import Attachment
# from langchain.messages import HumanMessage

# from agent.model import agent
# from agent.libs.image_data import image_url_to_data_url
# from agent.libs.context_schema import Context


# def chatbot_answer(
#     prompt: str,
#     user_id: int,
#     attachments: Sequence[Attachment] = (),
# ) -> str:
#     """
#     Processes a user's message and returns Hu Tao's response.

#     Supports text prompts and image attachments.

#     Args:
#         prompt: The user's text message.
#         user_id: Discord user ID, used as the LangGraph thread ID.
#         attachments: Images attached to the Discord message.

#     Returns:
#         str: The AI-generated response.
#     """

#     content = []

#     # Add the user's text if provided.
#     if prompt.strip():
#         content.append({
#             "type": "text",
#             "text": prompt,
#         })

#     # Process image attachments.
#     for attachment in attachments:

#         # Ignore non-image attachments.
#         if not attachment.content_type or not attachment.content_type.startswith("image/"):
#             continue

#         # Avoid processing excessively large images.
#         if attachment.size > 10 * 1024 * 1024:
#             continue

#         try:
#             image_data = image_url_to_data_url(attachment.url)

#             content.append({
#                 "type": "image_url",
#                 "image_url": image_data,
#             })

#         except Exception:
#             # Skip attachments that cannot be processed.
#             continue

#     # Nothing to send to the agent.
#     if not content:
#         return "I couldn't find any usable text or images in your message."

#     # Construct the user's message.
#     message = HumanMessage(content=content)

#     # Invoke the LangGraph agent.
#     result = agent.invoke(
#         {"messages": [message]},
#         config={
#             "configurable": {
#                 "thread_id": str(user_id),
#             }
#         },
#         context=Context(user_id, prompt, attachments),
#     )
    
#     # Debugging
#     # print("\n========== LANGGRAPH DEBUG ==========")

#     # for i, msg in enumerate(result.get("messages", [])):
#     #     print(f"\nMessage {i}")
#     #     print("Type:", type(msg).__name__)
#     #     print("Content:", repr(msg.content))
#     #     print("Tool calls:", getattr(msg, "tool_calls", None))

#     # print("=====================================\n")

#     # Extract the final response.
#     answer = result["messages"][-1].content

#     if isinstance(answer, str):
#         return answer

#     # Handle structured text content if returned by the model.
#     if isinstance(answer, list):
#         return "".join(
#             block["text"]
#             for block in answer
#             if isinstance(block, dict) and block.get("type") == "text"
#         )

#     return str(answer)


from collections.abc import Sequence
from threading import Lock

from discord import Attachment
from langchain.messages import HumanMessage, AIMessage, RemoveMessage

from agent.model import agent
from agent.libs.image_data import image_url_to_data_url
from agent.libs.context_schema import Context

import logging


logger = logging.getLogger(__name__)

# Maintain separate locks for individual conversations.
_user_locks: dict[int, Lock] = {}
_locks_guard = Lock()


def get_user_lock(user_id: int) -> Lock:
    """Get or create a lock for a user's conversation."""

    with _locks_guard:
        if user_id not in _user_locks:
            _user_locks[user_id] = Lock()

        return _user_locks[user_id]


def extract_answer(message: AIMessage) -> str:
    """Extract text from the final AI message."""

    if message.tool_calls:
        raise RuntimeError("Agent finished without producing a final response.")

    content = message.content

    if isinstance(content, str):
        answer = content.strip()

    elif isinstance(content, list):
        answer = "".join(
            block["text"]
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        ).strip()

    else:
        answer = ""

    if not answer:
        raise RuntimeError("Agent returned an empty response.")

    return answer


def rollback_checkpoint(config: dict, previous_ids: set[str]) -> None:
    """
    Remove messages added by a failed agent invocation.

    Preserves all messages that existed before the invocation.
    """

    state = agent.get_state(config)
    messages = state.values.get("messages", [])

    new_message_ids = [
        message.id
        for message in messages
        if message.id and message.id not in previous_ids
    ]

    if not new_message_ids:
        return

    agent.update_state(
        config,
        {
            "messages": [
                RemoveMessage(id=message_id)
                for message_id in new_message_ids
            ]
        }
    )


def chatbot_answer(
    prompt: str,
    user_id: int,
    attachments: Sequence[Attachment] = (),
) -> str:
    """
    Processes a user's message and returns Hu Tao's response.

    Rolls back newly checkpointed messages if the agent
    fails to generate a valid response.
    """

    content = []

    if prompt.strip():
        content.append({
            "type": "text",
            "text": prompt,
        })

    for attachment in attachments:

        if not attachment.content_type or not attachment.content_type.startswith("image/"):
            continue

        if attachment.size > 10 * 1024 * 1024:
            continue

        try:
            image_data = image_url_to_data_url(attachment.url)

            content.append({
                "type": "image_url",
                "image_url": image_data,
            })

        except Exception:
            logger.exception(
                "Failed to process image attachment: %s",
                attachment.filename
            )

    if not content:
        return "I couldn't find any usable text or images in your message."

    message = HumanMessage(content=content)

    config = {
        "configurable": {
            "thread_id": str(user_id),
        }
    }

    # Prevent concurrent modifications to the same conversation.
    with get_user_lock(user_id):

        # Save the IDs of messages already in the conversation.
        previous_state = agent.get_state(config)
        previous_messages = previous_state.values.get("messages", [])

        previous_ids = {
            message.id
            for message in previous_messages
            if message.id
        }

        try:
            result = agent.invoke(
                {"messages": [message]},
                config=config,
                context=Context(
                    user_id,
                    prompt,
                    list(attachments)
                ),
            )

            messages = result.get("messages", [])

            if not messages:
                raise RuntimeError("Agent returned no messages.")

            final_message = messages[-1]

            if not isinstance(final_message, AIMessage):
                raise RuntimeError(
                    "Agent did not finish with an AI response."
                )

            return extract_answer(final_message)

        except Exception:
            logger.exception(
                "Agent invocation failed for user %s. "
                "Rolling back conversation changes.",
                user_id
            )

            try:
                rollback_checkpoint(config, previous_ids)

            except Exception:
                logger.exception(
                    "Failed to rollback checkpoint for user %s.",
                    user_id
                )

            raise

