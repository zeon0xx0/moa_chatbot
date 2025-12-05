# #공공 api 불러오기

# import httpx
# import os 
# from dotenv import load_dotenv

# load_dotenv()

# YOUTH_API_KEY = os.getenv("YOUTH_API_KEY")
# YOUTH_API_URL = "https://www.youthcenter.go.kr/go/ythip/getPlcy"

# async def fetch_policies(keyword: str):
#   params = {
#     "apiKeyNm": YOUTH_API_KEY,
#     "apiSn": 86,
#     "pageNum": 1,
#     "pageSize": 30,
#     "mclsfNm": keyword,
#   }

#   async with httpx.AsyncClient() as client:
#     response = await client.get(YOUTH_API_URL, params=params)
#     if response.status_code == 200:
#       return response.json()
#     else:
#       print("API 호출 실패:", response.status_code)
#       return None

# # # 파일 제일 아래 추가
# # if __name__ == "__main__":
# #     import asyncio

# #     async def test():
# #         data = await fetch_policies("취업")
# #         print(data)  # API 응답이 잘 오면 JSON 형태로 출력될 거야

# #     asyncio.run(test())








#공공 api 불러오기
#지피티같슨
import httpx
import os 
from dotenv import load_dotenv

load_dotenv()

YOUTH_API_KEY = os.getenv("YOUTH_API_KEY")
YOUTH_API_URL = "https://www.youthcenter.go.kr/go/ythip/getPlcy"

async def fetch_policies(keyword: str = None, mclsfNm: str = None, min_age: int = None, max_age: int = None, region: str = None):
  """
  청년정책 API (검색 가능한 버전)
    - keyword: 정책명 또는 주요 단어 (ex. 자격증, 창업, 월세)
    - mclsfNm: 정책 중분류명 (ex. 취업, 창업, 주거)
    - min_age, max_age: 연령 조건
    - region: 지역명 (ex. 서울, 경기도, 거제시)
  """
  params = {
    "apiKeyNm": YOUTH_API_KEY,
    "apiSn": 86,
    "pageNum": 1,
    "pageSize": 30,
  }

  if keyword:
    params["plcyNm"] = keyword
  if mclsfNm:
    params["mclsfNm"] = mclsfNm
  if min_age:
    params["sprtTrgtMinAge"] = min_age
  if max_age:
    params["sprtTrgtMaxAge"] = max_age
  if region:
    params["zipCd"] = region


  async with httpx.AsyncClient(timeout=15.0) as client:
    response = await client.get(YOUTH_API_URL, params=params)
    if response.status_code == 200:
      #return response.json()
      data = response.json()  # 응답 데이터를 JSON 형태로 파싱
      # 로그로 반환된 데이터 확인
      return data

    else:
      print("API 호출 실패:", response.status_code)
      return None

# # 파일 제일 아래 추가
# if __name__ == "__main__":
#     import asyncio

#     async def test():
#         data = await fetch_policies("취업")
#         print(data)  # API 응답이 잘 오면 JSON 형태로 출력될 거야

#     asyncio.run(test())
