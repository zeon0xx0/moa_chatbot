from services.api_client import fetch_policies
import asyncio

async def test():
    data = await fetch_policies("경기도")
    first_policy = data["result"]["youthPolicyList"][0]
    print("정책명:", first_policy.get("plcyNm"))
    print("최소 연령:", first_policy.get("sprtTrgtMinAge"))
    print("최대 연령:", first_policy.get("sprtTrgtMaxAge"))
    print("연령 제한 여부:", first_policy.get("sprtTrgtAgeLmtYn"))

asyncio.run(test())
