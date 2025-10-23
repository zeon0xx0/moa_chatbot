from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import chat

app = FastAPI(title="Moa Chatbot")

#리액트랑 연결할 때 필요한 CORS 설정
app.add_middleware(
  CORSMiddleware,
  #allow_origins=["*"],
  allow_origins=["http://localhost:5173"],
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)

@app.get("/")
def home():
  return {
    "message": "챗봇 서버 잘 실행되고 있음"
  }

app.include_router(chat.router)