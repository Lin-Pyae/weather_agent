from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import asyncio
import os
from dotenv import load_dotenv

# Load env variables from .env if present
load_dotenv()

from agent import invoke_agent

app = FastAPI(title="Agri-Smart Agent API")

# Allow requests from the Vite Frontend (localhost:5173 / localhost:4173)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict to actual frontend domains
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None
    
class ChatResponse(BaseModel):
    response: str
    session_id: str | None = None

async def _invoke_agent_with_timeout(message: str, timeout_s: int = 3600) -> str:
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(invoke_agent, message),
            timeout=timeout_s,
        )
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="Agent response timed out")

@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest):
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    agent_reply = await _invoke_agent_with_timeout(req.message, timeout_s=3600)
    return ChatResponse(response=agent_reply, session_id=req.session_id)


@app.post("/api/agent", response_model=ChatResponse)
async def agent_endpoint(req: ChatRequest):
    """
    Primary AI Agent endpoint.
    Kept separate from /api/chat so frontend can evolve without breaking API contracts.
    """
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    agent_reply = await _invoke_agent_with_timeout(req.message, timeout_s=3600)
    return ChatResponse(response=agent_reply, session_id=req.session_id)

@app.get("/")
def health_check():
    return {"status": "Agri-Smart Agent Backend Running OK"}

if __name__ == "__main__":
    import uvicorn
    # Start the server on port 8000
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
