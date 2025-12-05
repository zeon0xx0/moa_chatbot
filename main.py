# 정상적인 코드
# from fastapi import FastAPI
# from fastapi.middleware.cors import CORSMiddleware
# from routers import chat

# app = FastAPI(title="Moa Chatbot")

# #리액트랑 연결할 때 필요한 CORS 설정
# app.add_middleware(
#   CORSMiddleware,
#   #allow_origins=["*"],
#   allow_origins=["http://localhost:5173"],
#   allow_credentials=True,
#   allow_methods=["*"],
#   allow_headers=["*"],
# )

# @app.get("/")
# def home():
#   return {
#     "message": "챗봇 서버 잘 실행되고 있음"
#   }

# app.include_router(chat.router)


# 실행 안되고 있는 코드
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from routers import chat
from services.chat_service import load_region_data, load_policy_names

app = FastAPI(title="Moa Chatbot")

@asynccontextmanager
async def lifespan(app: FastAPI):
  print("🔥 서버 시작: 초기 데이터 로딩 중...")
  await load_policy_names()
  await load_region_data()
  print("🚀 초기 데이터 로드 완료!")

  yield

  print("서버 종료 준비")

app = FastAPI(lifespan=lifespan)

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


# #카테고리별 대화
# from fastapi import FastAPI
# from fastapi.middleware.cors import CORSMiddleware
# from routers import chat

# app = FastAPI(title="Moa Chatbot")

# #리액트랑 연결할 때 필요한 CORS 설정
# app.add_middleware(
#   CORSMiddleware,
#   #allow_origins=["*"],
#   allow_origins=["http://localhost:5173"],
#   allow_credentials=True,
#   allow_methods=["*"],
#   allow_headers=["*"],
# )

# @app.get("/")
# def home():
#   return {
#     "message": "챗봇 서버 잘 실행되고 있음"
#   }

# app.include_router(chat.router)

