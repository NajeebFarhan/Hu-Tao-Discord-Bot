
from collections.abc import Sequence

from discord import Attachment
from langchain.messages import HumanMessage

from agent.model import agent
from agent.libs.image_data import image_url_to_data_url
from agent.libs.context_schema import Context


def chatbot_answer(
    prompt: str,
    user_id: int,
    attachments: Sequence[Attachment] = (),
) -> str:
    """
    Processes a user's message and returns Hu Tao's response.

    Supports text prompts and image attachments.

    Args:
        prompt: The user's text message.
        user_id: Discord user ID, used as the LangGraph thread ID.
        attachments: Images attached to the Discord message.

    Returns:
        str: The AI-generated response.
    """

    content = []

    # Add the user's text if provided.
    if prompt.strip():
        content.append({
            "type": "text",
            "text": prompt,
        })

    # Process image attachments.
    for attachment in attachments:

        # Ignore non-image attachments.
        if not attachment.content_type or not attachment.content_type.startswith("image/"):
            continue

        # Avoid processing excessively large images.
        if attachment.size > 10 * 1024 * 1024:
            continue

        try:
            image_data = image_url_to_data_url(attachment.url)

            content.append({
                "type": "image_url",
                "image_url": image_data,
            })

        except Exception:
            # Skip attachments that cannot be processed.
            continue

    # Nothing to send to the agent.
    if not content:
        return "I couldn't find any usable text or images in your message."

    # Construct the user's message.
    message = HumanMessage(content=content)

    # Invoke the LangGraph agent.
    result = agent.invoke(
        {"messages": [message]},
        config={
            "configurable": {
                "thread_id": str(user_id),
            }
        },
        context=Context(user_id, prompt, attachments),
    )
    
    # Debugging
    # print("\n========== LANGGRAPH DEBUG ==========")

    # for i, msg in enumerate(result.get("messages", [])):
    #     print(f"\nMessage {i}")
    #     print("Type:", type(msg).__name__)
    #     print("Content:", repr(msg.content))
    #     print("Tool calls:", getattr(msg, "tool_calls", None))

    # print("=====================================\n")

    # Extract the final response.
    answer = result["messages"][-1].content

    if isinstance(answer, str):
        return answer

    # Handle structured text content if returned by the model.
    if isinstance(answer, list):
        return "".join(
            block["text"]
            for block in answer
            if isinstance(block, dict) and block.get("type") == "text"
        )

    return str(answer)
