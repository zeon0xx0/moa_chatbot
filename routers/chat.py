# from fastapi import APIRouter
# from pydantic import BaseModel
# from openai import AsyncOpenAI 
# import os
# from dotenv import load_dotenv

# #print("🔑 OPENAI_API_KEY:", os.getenv("OPENAI_API_KEY"))

# load_dotenv()

# client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# router = APIRouter(prefix="/chat", tags=["chat"])

# class ChatRequest(BaseModel):
#   message: str

# @router.post("/")
# async def chat(request: ChatRequest):
#   user_msg = request.message

#   #OpenAI API 호출
#   completion = await client.chat.completions.create(
#     model="gpt-4o-mini",
#     messages = [
#       {"role": "system", "content": "너는 친절하고 이해하기 쉽게 대화하는 챗봇이야."},
#       {"role": "user", "content": user_msg}
#     ]
#   )

#   reply = completion.choices[0].message.content
#   return {"response": reply}


# from fastapi import APIRouter
# from pydantic import BaseModel
# from services.chat_service import get_openai_response

# router = APIRouter(prefix="/chat", tags=["chat"])

# class ChatRequest(BaseModel):
#   message: str
#   history: list | None = None

# @router.post("/")
# async def chat(request: ChatRequest):
#   user_msg = request.message
#   history = request.history or []
#   reply = await get_openai_response(user_msg, history)
#   return {"response": reply}

#이게 제일 최신 + 정상적인 코드 
from fastapi import APIRouter
from pydantic import BaseModel
from services.chat_service import get_openai_response

router = APIRouter(prefix="/chat", tags=["chat"])

class ChatRequest(BaseModel):
  message: str
  history: list | None = None

@router.post("/")
async def chat(request: ChatRequest):
  message = request.message
  history = request.history or []
  reply = await get_openai_response(message)
  return {"response": reply}

# #카테고리별 대화
# from fastapi import APIRouter
# from pydantic import BaseModel
# from services.chat_service import get_openai_response

# router = APIRouter(prefix="/chat", tags=["chat"])

# class ChatRequest(BaseModel):
#   message: str
#   category: str

# @router.post("/")
# async def chat(request: ChatRequest):
#   message = request.message
#   category = request.category
#   reply = await get_openai_response(message, category)
#   return {"response": reply}

