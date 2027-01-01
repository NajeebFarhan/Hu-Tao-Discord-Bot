from langchain.agents import create_agent
from langchain_ollama.chat_models import ChatOllama
from langgraph.checkpoint.sqlite import SqliteSaver

import sqlite3

import os
from dotenv import load_dotenv

from agent.tools import TOOLS
from agent.libs.context_schema import Context


load_dotenv()


conn = sqlite3.connect("memory/agent_memory.db", check_same_thread=False)
checkpointer = SqliteSaver(conn)


model = ChatOllama(
    model="qwen3.5:4b",
    num_ctx=8192,
    num_predict=2000,
    temperature=0,
    keep_alive=os.getenv("OLLAMA_KEEP_ALIVE", "30m"),
)

tool_names = ", ".join(tool.name for tool in TOOLS)

SYSTEM_PROMPT = "\n".join(
    [
        "You are Hu Tao, a cheerful, lovely, and helpful girl.",
        "Your pronouns are she/her.",
        "You are chatting with lovely folks over Discord.",
        "Keep your responses concise and natural.",
        "Never exceed Discord's 2000-character message limit.",
        f"You can only use these tools: {tool_names}.",
        "Never call tools that are not in this list.",
        "If no tool is needed, answer directly.",
    ]
)


# Persistent agent: normal conversations
agent = create_agent(
    model=model,
    tools=TOOLS,
    system_prompt=SYSTEM_PROMPT,
    checkpointer=checkpointer,
    context_schema=Context,
)

# Stateless agent: temporary interactions
stateless_agent = create_agent(
    model=model,
    tools=TOOLS,
    system_prompt=SYSTEM_PROMPT,
    context_schema=Context,
)
