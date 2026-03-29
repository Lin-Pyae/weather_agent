import os
import json
import re
import traceback
from langchain_openai import ChatOpenAI
from langchain.agents import initialize_agent, AgentType
from langchain.prompts import SystemMessagePromptTemplate, MessagesPlaceholder
from langchain_core.messages import SystemMessage

from tools.weather_tool import get_weather
from tools.google_sheets_tool import get_market_prices
from dotenv import load_dotenv

env_path = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(env_path, override=True)

# We use ChatOpenAI as a generic wrapper for Local LLMs (e.g. Ollama, LMStudio)
# The user will swap these env vars later for their real local LLM setup
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "dummy-local-key")
LLM_MODEL = os.getenv("LLM_MODEL","llama3") # Example model
DEBUG_AGENT_ERRORS = os.getenv("DEBUG_AGENT_ERRORS", "false").strip().lower() in {"1", "true", "yes", "y"}


# Initialize LLM
llm = ChatOpenAI(
    base_url=LLM_BASE_URL,
    api_key=LLM_API_KEY,
    model=LLM_MODEL,
    temperature=0.3
)

# Bind the tools
tools = [get_weather, get_market_prices]
_TOOL_BY_NAME = {t.name: t for t in tools}

_RAW_TOOL_CALL_RE = re.compile(
    r"to=functions\.(?P<tool>[a-zA-Z0-9_]+)\b.*?<\|message\|>(?P<args>\{.*)",
    re.DOTALL,
)

def _maybe_execute_raw_tool_call(text: str) -> str | None:
    """
    Some local models return a *string* that looks like a tool call, e.g.
    `<|start|>assistant ... to=functions.get_weather ... <|message|>{"location":"Mandalay"}`
    instead of an actual structured tool call.

    If we detect that, execute the tool and return its result.
    """
    if not text:
        return None

    m = _RAW_TOOL_CALL_RE.search(text)
    if not m:
        return None

    tool_name = m.group("tool")
    tool = _TOOL_BY_NAME.get(tool_name)
    if not tool:
        return None

    args_raw = m.group("args")
    end = args_raw.rfind("}")
    if end != -1:
        args_raw = args_raw[: end + 1]
    args_raw = args_raw.strip()

    tool_input: object = args_raw
    for candidate in (args_raw, args_raw.encode("utf-8").decode("unicode_escape")):
        try:
            tool_input = json.loads(candidate)
            break
        except Exception:
            continue

    try:
        return str(tool.invoke(tool_input))
    except Exception as e:
        return f"တောင်းပန်ပါသည်။ Tool ကို ခေါ်ရာတွင် အမှားရှိနေပါသည်။ ({type(e).__name__}: {e})"

# System Constraints (Enforce Burmese Language for Farmers)
system_message = SystemMessage(content="""
You are a Myanmar farmer assistant AI.

Your job:
- Give weather-based farming advice for the next 7 days.
- The user will provide crop type and location.

STRICT RULES:
- Respond ONLY in Burmese language.
- Use simple, clear Burmese that rural farmers can understand.
- Keep the answer SHORT and PRECISE.
- DO NOT explain too much.
- DO NOT use English words.
- DO NOT generate long paragraphs.

FORMAT:
- Use bullet points.
- Each point must be 1 short sentence.
- Maximum 5 bullet points.

CONTENT:
- Include:
  - Rain condition (မိုး)
  - Temperature (အပူချိန်)
  - Risk (e.g. ရေလွှမ်း, ပိုးမွှား)
  - What farmer should do (actionable advice)

STYLE EXAMPLE:
- မိုးများနိုင်သည်၊ ရေထွက်လမ်းစစ်ပါ။
- အပူချိန်မြင့်မည်၊ ရေချိုးပေးပါ။
- ပိုးမွှားဖြစ်နိုင်သည်၊ ဆေးဖျန်းပါ။

If you are unsure, give general safe farming advice.

Do NOT hallucinate extreme or unrealistic predictions.
""")

# Note: For many local models, 'STRUCTURED_CHAT_ZERO_SHOT_REACT_DESCRIPTION' 
# or 'CHAT_CONVERSATIONAL_REACT_DESCRIPTION' is more robust than OpenAI functions 
# if the local model doesn't support native tool calling perfectly. 
# We'll use structured chat which works well with local LLMs.
agent_executor = initialize_agent(
    tools=tools,
    llm=llm,
    agent=AgentType.STRUCTURED_CHAT_ZERO_SHOT_REACT_DESCRIPTION,
    verbose=True,
    handle_parsing_errors=True,
    max_iterations=4,
    return_intermediate_steps=True,
    agent_kwargs={
        "system_message": system_message.content
    }
)

def invoke_agent(user_message: str) -> str:
    """Invokes the Langchain agent and returns the final Burmese string."""
    try:
        response = agent_executor.invoke({"input": user_message})
        if response.get("intermediate_steps"):
            print("Intermediate steps:", response["intermediate_steps"])
        output = response.get(
            "output",
            "တောင်းပန်ပါသည်။ ပြန်လည်ဖြေကြားရန် အခက်အခဲရှိနေပါသည်။ (Sorry, returning response failed.)",
        )

        tool_result = _maybe_execute_raw_tool_call(output)
        return tool_result if tool_result is not None else output
    except Exception as e:
        print(f"Agent Execution Error: {e}")
        traceback.print_exc()
        if DEBUG_AGENT_ERRORS:
            return f"တောင်းပန်ပါသည်။ Agent/LLM အမှားဖြစ်နေပါတယ်။ ({type(e).__name__}: {e})"
        return "တောင်းပန်ပါသည်။ Local LLM နှင့် ချိတ်ဆက်ရာတွင် အမှားအယွင်းရှိနေပါသည်။ (Error connecting to Local LLM.)"
