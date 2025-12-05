# 더 고도화 (11/15)
# ============================================================
# GPT 1회 통합 버전 chat_service.py
# ============================================================

import os
import re
import json
import random
import logging
from openai import AsyncOpenAI
from dotenv import load_dotenv

from services.api_client import fetch_policies
from services.db_client import (
    fetch_policies_from_db,
    insert_policies_to_db,
    fetch_all_policies_from_db
)

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# -----------------------------------------
# 사용자별 대화 저장소
# -----------------------------------------
USER_CONTEXT = {}

def save_context(user_id, analysis):
    """
    사용자별로 나이, 지역, main_keyword, exact_policy 등을 저장
    """
    USER_CONTEXT[user_id] = {
        "age": analysis.get("age"),
        "age_min": analysis.get("age_min"),
        "age_max": analysis.get("age_max"),
        "region": analysis.get("region"),
        "main_keyword": analysis.get("main_keyword"),
        "keywords": analysis.get("keywords"),
        "exact_policy": analysis.get("exact_policy"),
    }

def load_context(user_id):
    return USER_CONTEXT.get(user_id, {})
# -----------------------------------------
# 정책명 리스트 로딩
# -----------------------------------------
POLICY_NAMES = []

async def load_policy_names():
    global POLICY_NAMES
    policies = await fetch_all_policies_from_db()
    POLICY_NAMES = [p["plcy_nm"] for p in policies if p.get("plcy_nm")]

def get_value(p, *keys):
    """
    snake_case와 camelCase 모두 안전하게 접근하는 헬퍼 함수
    """
    for k in keys:
        if k in p and p[k]:
            return p[k]
        
        #snake -> camel 변환
        camel = "".join([
            k.split("_")[0],
            *(x.title() for x in k.split("_")[1:])
        ])
        if camel in p and p[camel]:
            return p[camel]
        
    return None

def format_policy(p):
    name = get_value(p, "plcy_nm")
    summary = get_value(p, "plcy_expln_cn")
    support = get_value(p, "plcy_sprt_cn")
    url = get_value(p, "aply_url_addr")
    min_age = get_value(p, "sprt_trgt_min_age")
    max_age = get_value(p, "sprt_trgt_max_age")
    lclsf = get_value(p, "lclsf_nm")
    plcy_no = get_value(p, "plcy_no")

    text = ""
    text += f"- **ID**: {plcy_no}\n" 
    text += f"- **대분류**: {lclsf or '정보 없음'}\n"
    text += f"- **요약**: {summary[:120]+'...' if summary else '정보 없음'}\n"
    text += f"- **지원내용**: {support or '정보 없음'}\n"

    if min_age or max_age:
        text += f"- **지원연령**: {min_age or '?'}세 ~ {max_age or '?'}세\n"
    else:
        text += "- **지원연령**: 정보 없음\n"

    text += f"- **신청기간**: {get_value(p, 'aply_ymd') or '정보 없음'}\n"
    text += f"- **신청방법**: {get_value(p, 'plcy_aply_mthd_cn') or '정보 없음'}\n"
    text += f"- **심사방법**: {get_value(p, 'srng_mthd_cn') or '정보 없음'}\n"

    if url:
        text += f"- **신청 URL**: {url}\n"

    return text

def format_policy_list(policies):
    result = ""
    for i, p in enumerate(policies[:5], 1):
        result += f"## {i}. {get_value(p, 'plcy_nm')}\n"
        result += format_policy(p)
        result += "\n"

    return result
        
# -----------------------------------------
# 지역 리스트 자동 생성
# -----------------------------------------
REGION_LIST = [
    "서울","부산","대구","인천","광주","대전","울산","세종",
    "경기","강원","충북","충남",
    "경북","경남","전북","전남","제주"
]

async def load_region_data():
    global REGION_LIST
    # -----------------------------------------
    # 고정된 광역 지역 리스트
    # -----------------------------------------
    REGION_LIST = [
        "서울", "부산", "대구", "인천", "광주",
        "대전", "울산", "세종",
        "경기", "강원", "충북", "충남",
        "경북", "경남", "전북", "전남", "제주"
    ]
    print(f"🌍 REGION_LIST 로드됨: {REGION_LIST}")

def extract_age_info(text: str):
    text = text.strip()
    result = {
        "age": None,
        "age_min": None,
        "age_max": None,
    }
    # ------------------------------------
    # 1) 숫자 범위 20~30세
    # ------------------------------------
    m = re.search(r"(\d{1,2})\s*[\-~]\s*(\d{1,2})\s*(세|살)?", text)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        result["age_min"], result["age_max"] = min(a,b), max(a,b)
        return result
    # ------------------------------------
    # 2) 연령대: 20대, 30대
    # ------------------------------------
    m = re.search(r"(\d{2})\s*대", text)
    if m:
        base = int(m.group(1))
        result["age_min"], result["age_max"] = base, base + 9

        #초반/중반/후반
        if "초반" in text:
            result["age_max"] = base + 3
        elif "중반" in text:
            result["age_min"], result["age_max"] = base + 4, base + 6
        elif "후반" in text:
            result["age_min"], result["age_max"] = base + 7, base + 9
        return result
    
    # ------------------------------------
    # 3) 자연어 나이(ex. 열아홉, 스무살)
    # ------------------------------------
    KOREAN_NUM = {
        "열아홉": 19, "열아홉살": 19,
        "스무살": 20,
        "스물하나": 21, "스물한살": 21,
        "스물둘": 22, "스물두살": 22,
        "스물셋": 23, "스물세살": 23,
        "스물넷": 24, "스물네살": 24,
        "스물다섯": 25,
        "스물여섯": 26,
        "스물일곱": 27,
        "스물여덟": 28,
        "스물아홉": 29,
    }

    for k, v in KOREAN_NUM.items():
        if k in text:
            result["age"] = v
            return result
        
    # ------------------------------------
    # 4) 단일 나이
    # ------------------------------------
    m = re.search(r"(만\s*)?(\d{1,2})\s*(세|살)", text)
    if m:
        result["age"] = int(m.group(2))
        return result
    
    return result


# ============================================================
# GPT 1회 호출: 분석기
# ============================================================
# -----------------------------------------
# 🆕 정확한 정책명 탐지 개선 버전
# -----------------------------------------
async def analyze_message(user_message: str):
    def clean_text_for_policy_detection(text: str):
        # 1) 공백 제거
        t = re.sub(r"\s+", "", text)

        # 2) 지역명 제거 (정책명과 관계없는 단어)
        REGION_WORDS = [
            "서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종",
            "경기", "강원", "충북", "충남",
            "경북", "경남", "전북", "전남", "제주",
            # # 하위 지역명도 제거 (ex. 창원시, 강남구, 해운대 등)
            # "창원", "수원", "용인", "고양", "성남", "창원시",
            # "강남", "마포", "해운대", "유성", "노원", "송파",
            # "구", "군", "동"
        ]
        for reg in REGION_WORDS:
            t = t.replace(reg, "")

        # 3) 특수문자 제거
        t = re.sub(r"[^\w가-힣]", "", t)
        return t
    
    def normalize_policy_name(name: str):
        # 정책명은 공백만 제거 (절대 지역 제거 금지)
        return re.sub(r"\s+", "", name)


    def calc_policy_similarity(user_text: str, policy_name: str):
        """
        단어 기반 정책명 매칭 (지역문제 완전 해결)
        """
        # 정책명 단어 분리
        tokens = re.findall(r"[가-힣]+", policy_name)

        user_text = re.sub(r"\s+", "", user_text)

        if not tokens:
            return 0.0

        match_cnt = 0
        for token in tokens:
            if token in user_text:
                match_cnt += 1

        return match_cnt / len(tokens)


    # -----------------------------------------
    # 🔍 정확 정책명 탐지 (문제1 해결 핵심)
    # -----------------------------------------
    msg_clean = clean_text_for_policy_detection(user_message)

    exact_policy = None
    best_score = 0

    for name in POLICY_NAMES:
        name_clean = normalize_policy_name(name)
        score = calc_policy_similarity(msg_clean, name_clean)

        # 정책명 길이의 60% 이상 매칭되면 valid로 인정
        if score > best_score and score >= 0.6:
            best_score = score
            exact_policy = name

        # 동점일 경우 → 더 긴 정책명이 우선 (중요)
        elif score == best_score and exact_policy:
            if len(name) > len(exact_policy):
                exact_policy = name

    logger.info(f"[정책명 탐지] exact_policy = {exact_policy}")

    # -----------------------------------------------------
    # 🛑 정책명 오탐 방지: 정책명이 문장에 그대로 포함되지 않으면 무효 처리
    # -----------------------------------------------------
    if exact_policy and exact_policy.replace(" ", "") not in user_message.replace(" ", ""):
        logger.info("[정책명 탐지] 문자열 직접 포함 안 됨 → exact_policy 무효화")
        exact_policy = None


    # ------------------------------------------------------
    # 🧠 ② GPT 프롬프트 (기존 그대로 유지)
    # ------------------------------------------------------
    region_candidates = REGION_LIST


    # 3) GPT 프롬프트
    prompt = f"""
    너는 한국 청년 정책 챗봇 모아봇의 분석기야.
    아래 메시지를 분석해서 JSON으로만 출력해.
    만약 사용자가 '회사', '기업', '직장', '연봉', '채용', '회사 추천', '좋은 회사', '역삼동 회사' 등 '기업을 묻는 질문'이라면 이는 정책 추천 질문이 아니다. → is_policy_question = false 로 설정한다.

    출력은 반드시 아래 형식의 JSON 하나만:

    {{
      "intent": "",
      "keywords": [],
      "main_keyword": "",
      "detail": "",
      "age": null,
      "age_min": null,
      "age_max": null,
      "region": null,
      "is_policy_question": true/false,
      "multi_region_intersection": false,
      "exact_policy": "{exact_policy if exact_policy else ""}"
    }}

    intent는 반드시 다음 중 하나:
    ["인사","질문","감사","슬픔","분노","기쁨","불안"]
    ⚠️ 인사 분류 규칙
    - 사용자가 "안녕", "안녕하세요", "하이", "반가워", "헬로" 등 인사 표현만 보낸 경우
      intent = "인사"
      keywords = []
      main_keyword = ""
      is_policy_question = false

    detail은 반드시 다음 중 하나:
      ["제출서류", "신청방법", "지원내용", "신청기간", "심사방법", "신청url",  "지원대상최소연령", "지원대상최대연령", "최소연령", "최대연령","조회수", "지원규모", "주관기관", "주관기관명", ""]
    (못 찾으면 detail은 "")

    age 규칙:
    - "25세" → age = 25
    - "20~30세" → age_min = 20, age_max = 30
    = "20대" -> age_min = 20, age_max = 29

    ⚠️ 지역 처리 규칙 (시/군/구는 절대 추론 금지, 시/도는 완전 허용)

  1) 시·군·구 단위(“…구”, “…군”, “…동”으로 끝나는 모든 지역명)가 포함되면
    region = null 처리하고 상위지역 추론 금지.
    예: 해운대구, 강남구, 유성구, 마포구, 일산동 → region = null

  2) 시·군·구의 축약형 단어(해운대, 강남, 마포, 유성 등)가 등장해도
    region = null. 상위지역으로 절대 추론하지 마라.

  3) 반대로, 시·도 단위 지역명(광역/도 단위)은 그대로 region으로 인정한다.
    이것은 '추론'이 아니라 '공식 축약명칭 사용'이므로 허용.
    아래 단어는 입력 그대로 region에 포함해야 한다.
    ["서울","부산","대구","인천","광주","대전","울산","세종",
      "경기","강원","충북","충남","경북","경남","전북","전남","제주"]

  4) 정식 행정명칭이 들어올 경우에도 축약명칭으로 매핑하여 region에 포함한다.
    (이는 추론이 아니라 고정된 변환 규칙이다.)
    - 서울특별시 → 서울
    - 부산광역시 → 부산
    - 대구광역시 → 대구
    - 인천광역시 → 인천
    - 광주광역시 → 광주
    - 대전광역시 → 대전
    - 울산광역시 → 울산
    - 세종특별자치시 → 세종
    - 경상북도 → 경북
    - 경상남도 → 경남
    - 충청북도 → 충북
    - 충청남도 → 충남
    - 전라북도 → 전북
    - 전라남도 → 전남
    - 강원도 또는 강원특별자치도 → 강원
    - 제주특별자치도 → 제주

  5) 예시
    - “서울에서 복지 뭐 있어?” → region=["서울"]
    - “경기랑 서울에서 공통으로?” → region=["경기","서울"]
    - “대전 유성구 복지 알려줘” → region=null
    - “부산 해운대 복지 알려줘” → region=null
    - “경상남도 청년 복지” → region=["경남"]

  6) 핵심
    - 시/군/구 포함 → 무조건 region=null
    - 시/도 단어 등장 → 그대로 region에 포함
    - 정식 명칭 → 축약명칭으로 변환 후 region에 포함
    - 지역 확장/추론은 절대 금지하되, ‘행정명칭 → 축약명칭’ 변환만 예외적으로 허용



    keywords는 문장에서 ‘정책 주제’를 나타내는 핵심 단어들을
    여러 개 추출하여 리스트 형태로 넣는다.

    규칙:
    1) ‘정책’, ‘지원’ 같은 광범위한 단어는 keywords에 절대 포함시키지 않는다. 단, 사용자가 '복지'를 언급한 경우에는 keywords=["복지"]도 가능하다.
    2) 키워드는 반드시 '단일 명사' 형태여야 한다. (예: "주거 정책" → ["주거"], "취업지원" → ["취업"])
    2) 사람의 상태·조건·상황(예: 결혼, 여성, 임신, 미혼, 청년, 미취업, 대학 등) 포함
    3) 정책 이름이나 혜택 이름(예: 면접수당, 자격증시험비, 창업지원 등) 우선
    4) 문장에 여러 후보가 있으면 모두 리스트에 넣는다
    5) keywords 중에서 가장 핵심이 되는 단어 1개를 main_keyword로 넣는다
    6) 정책명이 exact_policy로 감지된 경우, keywords 리스트의 가장 앞에 exact_policy를 반드시 포함시키고, main_keyword도 exact_policy로 설정해야 한다.

    
  규칙(강화):
  1) keywords는 반드시 “정책을 찾는 목적에 직접 관련된 단어(주제)”여야 한다.
    예: 이사, 월세, 주거, 취업, 창업, 교통, 자격증, 시험, 면접 등
  2) “준비 중”, “하고 있음”과 같은 표현이 포함되면 행동/상황 단어를 우선:
    - “이사 준비 중” → ["이사"]
    - “취업 준비 중” → ["취업"]
    - “창업 준비 중” → ["창업"]

  3) 여러 개 후보가 있을 경우 모두 넣되,
    main_keyword는 가장 정책 주제를 대표하는 단어로 설정.
  4) exact_policy가 감지되면 keywords 맨 앞에 exact_policy를 넣고 main_keyword도 exact_policy로 고정.

    추가 규칙:

    - 다음 표현이 포함되면 사용자의 의도는 “정책 추천”이다:
      ["추천", "알려줘", "뭐 있어", "뭐 있음", "있을까", "받을 수 있는", "가능한"]

    - 이 경우 detail은 "" (빈 문자열)이어야 하며,
      특정 정책의 필드를 묻는 detail 값으로 매핑하지 않는다.

    - 나이나 연령대가 포함되어 있으면서 detail 단어가 없으면
      이는 "조건 기반 정책 추천"으로 판단해야 한다.

    - "최소 연령", "최대 연령" 등 detail 단어가 실제로 문장 안에서 직접 언급된 경우에만
      detail을 해당 값으로 설정한다.
      (예: “최소 연령이 뭐야?”만 detail=최소연령으로 설정)

    - 사용자 문장에 아래 표현 중 하나라도 포함되면, 이는 "두 지역에서 공통으로 받을 수 있는 정책"을 묻는 것이다:
    ["공통", "둘 다", "두 지역", "두 곳", "같이", "동시에", "공통적으로", "둘 모두"]
    이 경우 "multi_region_intersection": true 로 설정한다. 그렇지 않으면 multi_region_intersection: false로 설정한다.

    단, 사용자가 "각각", "따로", "경기 복지 / 서울 복지", 
    "경기 먼저, 서울", "서울은 뭐야? 경기는?" 등 
    '지역별로 따로 알려달라'는 표현을 사용하면

    → multi_region_intersection = false
    → region에는 ["경기", "서울"] 두 개 모두 포함한다.


    사용자 메시지: {user_message}
    """

    completion = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0
    )

    txt = completion.choices[0].message.content
    gpt_result = json.loads(re.search(r"\{.*\}", txt, re.S).group())

    gpt_keywords = gpt_result.get("keywords") or []
    main_keyword = gpt_result.get("main_keyword") or (gpt_keywords[0] if gpt_keywords else None)
    
    gpt_result["keywords"] = gpt_keywords
    gpt_result["main_keyword"] = main_keyword

    rule_age = extract_age_info(user_message)

    final_age = rule_age["age"] or gpt_result.get("age")
    final_age_min = rule_age["age_min"] or gpt_result.get("age_min")
    final_age_max = rule_age["age_max"] or gpt_result.get("age_max")

    gpt_result["age"] = final_age
    gpt_result["age_min"] = final_age_min
    gpt_result["age_max"] = final_age_max

    logger.info(f"분석 결과: {gpt_result}")

    if exact_policy:
        gpt_result["keywords"] = [exact_policy]
        gpt_result["main_keyword"] = exact_policy

    # -----------------------------------------
    # 복지 keyword 자동 보정
    # -----------------------------------------
    if "복지" in user_message:
        # 키워드가 아무것도 없으면 '복지'를 기본값으로 넣기
        if not gpt_result.get("keywords"):
            gpt_result["keywords"] = ["복지"]
            gpt_result["main_keyword"] = "복지"
        # 복지가 리스트 안에 없으면 추가
        elif "복지" not in gpt_result["keywords"]:
            gpt_result["keywords"].append("복지")
    


    return gpt_result

# ============================================================
# 안전 필터: 정책명/요약에 keyword 실제 포함 여부
# ============================================================
def is_relevant_policy(p, keywords):
    name = (p.get("plcy_nm") or p.get("plcyNm") or "").lower()
    summary = (p.get("plcy_expln_cn") or p.get("plcyExplnCn") or "").lower()

    for kw in keywords:
        kw = kw.lower()
        if kw in name or kw in summary:
            return True
    return False
    
# ============================================================
# db fallback
# ============================================================
async def search_db_with_keywords(main_keyword, keywords, region, age, age_min, age_max):
    if main_keyword: 
        res = await fetch_policies_from_db(
            keyword=main_keyword,
            region=region,
            age=age,
            age_min=age_min,
            age_max=age_max
        )

        res = [p for p in res if is_relevant_policy(p, [main_keyword])]
        if res:
            return res
        
    for kw in keywords:
        if kw == main_keyword:
            continue
            
        res = await fetch_policies_from_db(
                keyword=kw,
                region=region,
                age=age,
                age_min=age_min,
                age_max=age_max
        )
        res = [p for p in res if is_relevant_policy(p, [kw])]
        if res:
                return res
        
    return []
    
# ============================================================
# api fallback
# ============================================================
async def search_api_with_keywords(main_keyword, keywords):
    tried = set()

    if main_keyword: 
        api = await fetch_policies(main_keyword)
        items = api.get("result", {}).get("youthPolicyList", [])
        items = [p for p in items if is_relevant_policy(p, [main_keyword])]

        if items:
            return items
        tried.add(main_keyword)

    for kw in keywords:
        if kw in tried:
            continue
        tried.add(kw)

        api = await fetch_policies(kw)
        items = api.get("result", {}).get("youthPolicyList", [])
        items = [p for p in items if is_relevant_policy(p, [kw])]
        if items:
            return items
        
    return []

# ============================================================
# 상세 필드 맵핑
# ============================================================
DETAIL_MAP = {
    "제출서류": "sbmsn_dcmnt_cn",
    "신청방법": "plcy_aply_mthd_cn",
    "지원내용": "plcy_sprt_cn",
    "신청기간": "aply_ymd",
    "심사방법": "srng_mthd_cn",
    "신청url": "aply_url_addr",
    "지원대상최소연령": "sprt_trgt_min_age",
    "지원대상최대연령": "sprt_trgt_max_age",
    "최소연령": "sprt_trgt_min_age",
    "최대연령": "sprt_trgt_max_age",
    "조회수": "inq_cnt",
    "지원규모": "sprt_scl_cnt",
    "주관기관": "sprvsn_inst_cd_nm",
    "주관기관명": "sprvsn_inst_cd_nm",
}


# ============================================================
# 최종 응답 생성 (GPT 사용 안함)
# ============================================================
async def get_openai_response(user_message: str, user_id: str = "default"):
    try:
        # -------------------------------
        # Step 1: GPT 1회로 분석
        # -------------------------------
        analysis = await analyze_message(user_message)
        context = load_context(user_id)
        original_region_names = analysis.get("region")

        if not analysis.get("age") and context.get("age"):
            analysis["age"] = context["age"]

        # if (not analysis.get("region") or analysis.get("region") == []) and context.get("region"):
        #     analysis["region"] = context["region"]

        if (not analysis.get("main_keyword") or analysis.get("main_keyword") == "") and context.get("main_keyword"):
            analysis["main_keyword"] = context["main_keyword"]
        # if not analysis.get("exact_policy") and context.get("exact_policy"):
        analysis["exact_policy"] = analysis.get("exact_policy") or ""
        
        save_context(user_id, analysis)

        intent = analysis["intent"]
        keywords = analysis.get("keywords", [])
        main_keyword = analysis.get("main_keyword") or (keywords[0] if keywords else None)
        detail = analysis["detail"]
        region = analysis["region"]
        age = analysis["age"]
        exact = analysis["exact_policy"]
        age_min = analysis["age_min"]
        age_max = analysis["age_max"]

        # -------------------------------
        # Step 2: 감정 intent 처리
        # -------------------------------
        emotion_responses = {
            "인사": "안녕하세요! 반가워요 😊 어떤 복지를 찾고 있나요?",
            "감사": "도움이 되었다니 기뻐요 😊",
            "슬픔": "많이 힘드셨죠 💬 제가 도와드릴게요.",
            "분노": "답답했겠어요. 함께 해결책을 찾아볼게요.",
            "기쁨": "좋은 일이 있었군요 ☀️",
            "불안": "걱정될 수 있어요. 천천히 함께 알아봐요.",
        }

        # if analysis.get("is_policy_question") is False:
        #   # 사용자 메시지에서 추출한 지역
        #   user_region = analysis.get("region") or "청년"

        #   return (
        #       f"저는 청년 복지 정책을 안내하는 챗봇 **모봇**이에요! 🤖✨\n\n"
        #       f"해당 질문은 제가 도와드릴 수 없지만,\n"
        #       f"해당 지역에서 생활하는 청년에게 도움이 되는 **지원금·주거·취업 복지**는 알려줄 수 있어요!\n\n"
        #       "혹시 어떤 분야가 궁금하신가요? (예: **주거 / 취업 / 생활 / 건강**)"
        #   )

        if intent != "질문":
            return emotion_responses.get(intent, "어떤 정보를 도와드릴까요?")
        
        # ----------------------------------
        # 지역 유효성 검증 (광역시/도만 허용)
        # ----------------------------------
        VALID_REGIONS = [
            "강원", "경기", "경남", "경북",
            "광주", "대구", "대전", "부산",
            "서울", "세종", "울산", "인천",
            "전남", "전북", "제주", "충남", "충북",
        ]
        
        # region을 항상 배열로 보정
        region_raw = analysis.get("region")

        if isinstance(region_raw, str):
            user_regions = [t for t in re.split(r"[,\s/]+", region_raw) if t]
        elif isinstance(region_raw, list):
            user_regions = region_raw
        else:
            user_regions = []


        # ----------------------------------
        # 1) 구/군/동 포함된 경우 (사용자 입력 기준)
        # ----------------------------------
        # 광역지역 포함 여부 체크
        contains_valid_region = any(r in user_message for r in VALID_REGIONS)

        # 광역지역이 아닌 경우에만 구/군/동 패턴 검사 적용
        if not contains_valid_region:
            if re.search(r"[가-힣]+(구|군|동)\b", user_message):
                analysis["region"] = None
                analysis["multi_region_intersection"] = False

                return (
                    "입력하신 지역에는 **구/군/동 단위**가 포함되어 있어서 "
                    "정확한 정책 검색이 어려워요 😢\n\n"
                    "정책은 **광역 단위(시/도)** 기준으로 제공되기 때문에\n"
                    "아래 지역명만 사용해주세요!\n\n"
                    "✔ 가능한 지역:\n" +
                    ", ".join(VALID_REGIONS)
                )
        # ----------------------------------
        # 1-2) 축약 하위지역명 (해운대/강남/유성/마포 등)
        # ----------------------------------
        BANNED_SUBREGIONS = ["해운대", "강남", "유성", "마포"]

        if any(sr in user_message for sr in BANNED_SUBREGIONS):
            analysis["region"] = None
            analysis["multi_region_intersection"] = False

            return (
                "입력하신 지역에는 **하위 행정구역(해운대, 강남 등)**이 포함되어 있어 "
                "정확한 정책 검색이 어려워요 😢\n\n"
                "정책은 **광역 단위(시/도)** 기준으로 제공되므로,\n"
                "서울·부산·대구·대전 같은 광역 지역명으로 다시 알려주세요!\n\n"
                "✔ 가능한 지역:\n" +
                ", ".join(VALID_REGIONS)
            )
        
        REGION_NORMALIZATION = {
          "서울특별시": "서울",
          "부산광역시": "부산",
          "대구광역시": "대구",
          "인천광역시": "인천",
          "광주광역시": "광주",
          "대전광역시": "대전",
          "울산광역시": "울산",
          "세종특별자치시": "세종",
          "경상북도": "경북",
          "경상남도": "경남",
          "충청북도": "충북",
          "충청남도": "충남",
          "전라북도": "전북",
          "전라남도": "전남",
          "강원도": "강원",
          "제주특별자치도": "제주",
      }

      # ▶▶ 여기서 user_regions를 축약형으로 변환
        user_regions = [REGION_NORMALIZATION.get(r, r) for r in user_regions]
        # GPT가 '서울특별', '서울특별시', '서울시' 등으로 추론해도 전부 '서울'로 보정
        for idx, r in enumerate(user_regions):
            for full, short in REGION_NORMALIZATION.items():
                # full.startswidth → 확장된 행정명칭 대비
                if r.startswith(full.replace("시","")) or full.startswith(r):
                    user_regions[idx] = short


        # ----------------------------------
        # 2) 광역시/도 정식명칭 차단 (서울특별시, 경상북도 등)
        # ----------------------------------
        BANNED_FULL_NAMES = [
            "서울특별시", "부산광역시", "대구광역시", "인천광역시",
            "광주광역시", "대전광역시", "울산광역시", "세종특별자치시",
            "경상북도", "경상남도", "충청북도", "충청남도",
            "전라북도", "전라남도", "강원도", "제주특별자치도"
        ]

        if any(r in BANNED_FULL_NAMES for r in user_regions):
            analysis["region"] = None
            analysis["multi_region_intersection"] = False

            return (
                "정책은 **축약된 시/도 명칭**으로 제공되고 있어요 😊\n"
                "예: '서울특별시 → 서울', '경상북도 → 경북'\n\n"
                "✔ 가능한 지역:\n" +
                ", ".join(VALID_REGIONS)
            )


        # 3) VALID_REGIONS에 없는 지역은 null 처리
        for r in user_regions:
            if r not in VALID_REGIONS:
                analysis["region"] = None
                analysis["multi_region_intersection"] = False
                return (
                    f"'{r}' 지역은 지원되는 행정구역이 아니에요 😢\n\n"
                    "정책은 아래의 **광역 단위 지역명**만 사용할 수 있어요!\n\n"
                    "✔ 가능한 지역:\n" +
                    ", ".join(VALID_REGIONS)
                )

        # -------------------------------
        # 멀티 지역 처리 로직 처리
        # -------------------------------
        region = analysis.get('region')
        if isinstance(region, str):
            user_regions = [region]
        else:
            user_regions = region or []

        multi_intersection = analysis.get("multi_region_intersection") is True


        # (A) 여러 지역 + 각각 요청 → 개별 정책 출력
        if len(user_regions) >= 2 and not multi_intersection:
            final_text = ""

            for r in user_regions:
                region_policies = await fetch_policies_from_db(
                    keyword=main_keyword,
                    region=r,
                    age=age,
                    age_min=age_min,
                    age_max=age_max
                )

                if not region_policies:
                    final_text += f"### 📌 {r} 지역에서 '{main_keyword}' 관련 복지를 찾지 못했어요.\n\n"
                    continue

                final_text += f"## 📌 {r} 지역에서 받을 수 있는 복지\n"
                final_text += format_policy_list(region_policies)
                final_text += "\n\n"

            return final_text


        # (B) 여러 지역 + 공통 정책 요청 → 교집합 계산
        if len(user_regions) >= 2 and multi_intersection:
            policies_by_region = []

            for r in user_regions:
                result = await fetch_policies_from_db(
                    keyword=main_keyword,
                    region=r,
                    age=age,
                    age_min=age_min,
                    age_max=age_max
                )
                policies_by_region.append(result)

            if len(policies_by_region) >= 2:
                common_ids = set(p["plcy_no"] for p in policies_by_region[0])
                for arr in policies_by_region[1:]:
                    common_ids &= set(p["plcy_no"] for p in arr)

                policies = [p for p in policies_by_region[0] if p["plcy_no"] in common_ids]

                if not policies:
                    combined = " / ".join(user_regions)
                    return (
                        f"{combined}에서 공통으로 받을 수 있는 복지는 아직 없는 것 같아요 🥺\n"
                        "하지만 각 지역별 복지는 따로 알려줄 수 있어요!"
                    )

                return format_policy_list(policies)

        

        # -------------------------------
        # Step 3: 정확한 정책명 탐지 시 (exact_policy)
        # -------------------------------
        if exact:
            policies = await fetch_policies_from_db(keyword=exact)
            if not policies:
                return f"'{exact}' 정책 정보를 찾지 못했어요."

            p = policies[0]

            if detail in DETAIL_MAP:
                field = DETAIL_MAP[detail]
                value = p.get(field) or p.get(field.replace("_", ""))            
                
                # 1) 없는 값 처리
                if not value or value == "null":
                    return f"**[{p.get('plcy_nm')}]** 정책의 **{detail}** 정보는 제공되지 않았어요."

                # 3) 조회수
                if detail == "조회수":
                    return f"**[{p.get('plcy_nm')}]** 정책은 **총 {value}회 조회**되었어요."

                # 4) 지원규모
                if detail == "지원규모":
                    return f"**[{p.get('plcy_nm')}]** 정책의 **지원 규모는 {value}명(건)** 정도예요."

                # 5) 주관 기관명
                if detail in ["주관기관", "주관기관명"]:
                    return f"**[{p.get('plcy_nm')}]** 정책의 **주관 기관은 '{value}'** 입니다."
            
                # 2) 연령 관련 detail
                if detail in ["지원대상최대연령", "최대연령"]:
                    max_age = int(value)
                    user_age = age

                    if user_age is not None:
                        if user_age <= max_age:
                            return f"네! **{user_age}세는 이 정책 신청 가능 연령에 포함돼요.** (최대 연령 {max_age}세)"
                        
                        else:
                            return f"아니요. **{user_age}세는 지원 대상이 아니에요. 최대 연령은 {max_age}세예요.**"
                    return f"**[{p.get('plcy_nm')}]** 정책의 지원 대상 **최대 연령은 {max_age}세**예요."

                if detail in ["지원대상최소연령", "최소연령"]:
                    min_age = int(value)
                    user_age = age

                    if user_age is not None:
                        if user_age >= min_age:
                            return f"네! **{user_age}세는 이 정책을 신청할 수 있어요.** (최소 연령 {min_age}세)"
                        else:
                            return f"아니요. **{user_age}세는 아직 신청할 수 없어요. 최소 연령은 {min_age}세예요.**"
                    return f"**[{p.get('plcy_nm')}]** 정책의 지원 대상 **최소 연령은 {min_age}세**예요."
                # 6) 기본 출력
                return f"**[{p.get('plcy_nm')}]**\n요청하신 **{detail}** 정보입니다:\n\n{value}"


            # 기본 정책 출력
            return format_policy(p)

        # -------------------------------
        # Step 4: keyword 기반 검색
        # -------------------------------
        if not main_keyword:
            return "어떤 복지를 찾고 싶으신가요? 예: ‘취업 복지’ ‘자격증 지원’"
        
        region_list = analysis.get("region")
        if isinstance(region_list, list) and region_list:
            region = region_list[0]
        else:
            region = region_list

        policies = await search_db_with_keywords(
            main_keyword, keywords, region, age, age_min, age_max
        )

        # -------------------------------
        # Step 5: DB 없으면 API로 fallback
        # -------------------------------
        if not policies:
            items = await search_api_with_keywords(main_keyword, keywords)
            if items:
                await insert_policies_to_db(items)
                policies = items
            else:
                return f"'{main_keyword}' 관련 정책을 찾지 못했어요.'"

        filtered = []

        for policy in policies:

            # -------------------------------
            # 1) 나이 필터링
            # -------------------------------
            if age or age_min or age_max:
                min_age = get_value(policy, "sprt_trgt_min_age")
                max_age = get_value(policy, "sprt_trgt_max_age")

                if not min_age and not max_age:
                    continue

                if age is not None:
                    if min_age and age < int(min_age):
                        continue
                    if max_age and age > int(max_age):
                        continue
                
                if age_min is not None:
                    if min_age and age_min < int(min_age):
                        continue
                if age_max is not None:
                    if max_age and age_max > int(max_age):
                        continue

            # -------------------------------
            # 2) 지역 필터링
            # -------------------------------
            if region:
              policy_region = policy.get("region") or "전국"

              # 전국 정책은 모든 지역 통과
              if policy_region == "전국":
                  pass
              else:
                  # 포함 비교 (서울 → 서울특별시 / 서울시 / 서울 광역 포함)
                  if region not in policy_region:
                      continue


            filtered.append(policy)

        policies = filtered

        if not policies:
            return "요청하신 조건에 맞는 정책을 찾지 못했어요."
        
        p = policies[:3]  # 가장 관련 높은 정책no -> 최대 3개까지로 수정

        # -------------------------------
        # Step 6: detail 요청 처리
        # -------------------------------
        if detail in DETAIL_MAP:
            field = DETAIL_MAP[detail]
            value = p.get(field) or p.get(field.replace("_", ""))

            # 1) 없는 값 처리
            if not value or value == "null":
                return f"**[{p.get('plcy_nm')}]** 정책의 **{detail}** 정보는 제공되지 않았어요."

            # 2) 연령 관련 detail
            if detail in ["지원대상최소연령", "최소연령"]:
                return f"**[{p.get('plcy_nm')}]** 정책의 지원 대상 **최소 연령은 {value}세**예요."

            if detail in ["지원대상최대연령", "최대연령"]:
                return f"**[{p.get('plcy_nm')}]** 정책의 지원 대상 **최대 연령은 {value}세**예요."

            # 3) 조회수
            if detail == "조회수":
                return f"**[{p.get('plcy_nm')}]** 정책은 **총 {value}회 조회**되었어요."

            # 4) 지원규모
            if detail == "지원규모":
                return f"**[{p.get('plcy_nm')}]** 정책의 **지원 규모는 {value}명(건)** 정도예요."

            # 5) 주관 기관명
            if detail in ["주관기관", "주관기관명"]:
                return f"**[{p.get('plcy_nm')}]** 정책의 **주관 기관은 '{value}'** 입니다."

            # 6) 기본 출력
            return f"**[{p.get('plcy_nm')}]**\n요청하신 **{detail}** 정보입니다:\n\n{value}"

            
        return format_policy_list(policies)

    except Exception as e:
        logger.error(f"❌ Error: {e}")
        return "오류가 발생했어요. 잠시 후 다시 시도해주세요."


