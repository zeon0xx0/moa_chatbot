# #gpt
# import aiomysql
# import os 
# import logging
# from dotenv import load_dotenv

# load_dotenv()
# logger = logging.getLogger(__name__)

# async def get_connection():
#   conn = await aiomysql.connect(
#     host=os.getenv("DB_HOST"),
#     port= 3306,
#     user=os.getenv("DB_USER"),
#     password=os.getenv("DB_PASSWORD"),
#     db=os.getenv("DB_NAME"),
#     charset="utf8mb4",
#   )
#   return conn

# async def fetch_policies_from_db(keyword: str):
#     conn = await get_connection()
#     try:
#         async with conn.cursor(aiomysql.DictCursor) as cursor:
#             query = """
#                 SELECT *
#                 FROM youth_policy_chatbot
#                 WHERE plcy_nm LIKE %s OR plcy_kywd_nm LIKE %s
#                 LIMIT 10;
#             """
#             await cursor.execute(query, (f"%{keyword}%", f"%{keyword}%"))
#             result = await cursor.fetchall()
#             return result
#     except Exception as e:
#         import logging
#         logging.error(f"❌ DB fetch 중 오류: {e}")
#         return []
#     finally:
#         await conn.ensure_closed()


# async def insert_policies_to_db(policies):
#     conn = await get_connection()
#     try:
#         async with conn.cursor() as cursor:
#             for p in policies:
#                 query = """
#                     INSERT INTO youth_policy_chatbot (
#                         plcy_no, plcy_nm, plcy_expln_cn, plcy_kywd_nm,
#                         lclsf_nm, mclsf_nm, plcy_sprt_cn, plcy_aply_mthd_cn, sbmsn_dcmnt_cn
#                     )
#                     VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
#                     ON DUPLICATE KEY UPDATE
#                         plcy_nm=VALUES(plcy_nm),
#                         plcy_expln_cn=VALUES(plcy_expln_cn),
#                         plcy_kywd_nm=VALUES(plcy_kywd_nm),
#                         plcy_sprt_cn=VALUES(plcy_sprt_cn);
#                 """
#                 await cursor.execute(query, (
#                     p.get('plcy_no') or p.get('plcyNo'),
#                     p.get('plcy_nm') or p.get('plcyNm'),
#                     p.get('plcy_expln_cn') or p.get('plcyExplnCn'),
#                     p.get('plcy_kywd_nm') or p.get('plcyKywdNm'),
#                     p.get('lclsf_nm') or p.get('lclsfNm'),
#                     p.get('mclsf_nm') or p.get('mclsfNm'),
#                     p.get('plcy_sprt_cn') or p.get('plcySprtCn'),
#                     p.get('plcy_aply_mthd_cn') or p.get('plcyAplyMthdCn'),
#                     p.get('sbmsn_dcmnt_cn') or p.get('sbmsnDcmntCn'),
#                 ))
#             await conn.commit()
#             print(f"✅ {len(policies)}건의 정책이 youth_policy_chatbot에 저장됨")
#     except Exception as e:
#         print(f"❌ DB 저장 오류: {e}")
#     finally:
#         await conn.ensure_closed()



# if __name__ == "__main__":
#     import asyncio
#     async def test():
#         results = await fetch_policies_from_db("창업")
#         print(results)
#     asyncio.run(test())


# 50개의 컬럼 전부 포함하도록
#gpt
import aiomysql
import os 
import logging
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

async def get_connection():
  conn = await aiomysql.connect(
    host=os.getenv("DB_HOST"),
    port= 3306,
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    db=os.getenv("DB_NAME"),
    charset="utf8mb4",
  )
  return conn

# =========================================
# db 전체 정책
# =========================================
async def fetch_all_policies_from_db():
    conn = await get_connection()
    try:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute("SELECT plcy_nm FROM youth_policy_chatbot")
            return await cursor.fetchall()
    except Exception as e:
        logger.error(f"db 전체 정책 조회 오류: {e}")
        return []
    finally:
        conn.close()

# # =========================================
# # zip_cd 자동 추출용 함수
# # =========================================
# async def get_all_zip_codes():
#     conn = await get_connection()
#     try:
#         async with conn.cursor(aiomysql.DictCursor) as cursor:
#             await cursor.execute("""
#                 SELECT DISTINCT zip_cd 
#                 FROM youth_policy_chatbot
#                 WHERE zip_cd IS NOT NULL AND zip_cd != ''
#             """)
#             rows = await cursor.fetchall()
#             return [row["zip_cd"] for row in rows]
#     except Exception as e:
#         logger.error(f"zip_cd 조회 오류: {e}")
#         return []
#     finally:
#         await conn.ensure_closed()

# =========================================
# 지역 + 나이 + 키워드 기반 정책 검색
# =========================================
async def fetch_policies_from_db(keyword: str, region=None, age=None, age_min=None, age_max=None):
    conn = await get_connection()
    try:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            #1. 키워드 검색
            conditions = [
                "(plcy_nm LIKE %s OR plcy_kywd_nm LIKE %s)"
            ]
            params = [f"%{keyword}%", f"%{keyword}%"]

            #2. 지역 조건
            if region:
              conditions.append("region LIKE %s")
              params.append(f"%{region}%")

            #3. 나이 조건
            if age is not None:
                user_min, user_max = age, age
            elif age_min is not None and age_max is not None:
                user_min, user_max = age_min, age_max 
            else:
                user_min = user_max = None  

            if user_min is not None and user_max is not None:
                conditions.append("""
                    (
                        (sprt_trgt_min_age IS NULL OR sprt_trgt_min_age <= %s)
                        AND
                        (sprt_trgt_max_age IS NULL OR sprt_trgt_max_age >= %s)
                    )
                """)
                params.extend([user_min, user_max]) 

            where_clause = " AND ".join(conditions)
            query = f"SELECT * FROM youth_policy_chatbot WHERE {where_clause} LIMIT 20;"

            await cursor.execute(query, params)
            return await cursor.fetchall()
    
    except Exception as e:
        import logging
        logging.error(f"❌ DB fetch 중 오류: {e}")
        return []
    finally:
        await conn.ensure_closed()

# =========================================
# 정책 전체 INSERT (50개 필드 모두 저장)
# =========================================
async def insert_policies_to_db(policies):
    conn = await get_connection()
    try:
        async with conn.cursor() as cursor:
            for p in policies:
               query = """
                INSERT INTO youth_policy_chatbot (
                    plcy_no, plcy_nm, plcy_expln_cn, plcy_kywd_nm,
                    lclsf_nm, mclsf_nm, pvsn_inst_group_cd, plcy_pvsn_mthd_cd,
                    plcy_sprt_cn, sprt_scl_cnt, sprt_scl_lmt_yn, sprt_arvl_seq_yn,
                    aply_prd_se_cd, aply_ymd, biz_prd_se_cd, biz_prd_bgng_ymd,
                    biz_prd_end_ymd, biz_prd_etc_cn, plcy_aply_mthd_cn, srng_mthd_cn,
                    aply_url_addr, sbmsn_dcmnt_cn, etc_mttr_cn, ref_url_addr1,
                    ref_url_addr2, sprt_trgt_min_age, sprt_trgt_max_age,
                    sprt_trgt_age_lmt_yn, mrg_stts_cd, earn_cnd_se_cd, earn_min_amt,
                    earn_max_amt, earn_etc_cn, add_aply_qlfc_cnd_cn, ptcp_prp_trgt_cn,
                    region, plcy_major_cd, job_cd, school_cd, s_biz_cd,
                    sprvsn_inst_cd_nm, oper_inst_cd_nm, rgtr_inst_cd_nm,
                    rgtr_up_inst_cd_nm, rgtr_hghrk_inst_cd_nm,
                    inq_cnt, frst_reg_dt, last_mdfcn_dt
                )
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                        %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                        %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                        %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON DUPLICATE KEY UPDATE
                    plcy_nm = VALUES(plcy_nm),
                    plcy_expln_cn = VALUES(plcy_expln_cn),
                    plcy_kywd_nm = VALUES(plcy_kywd_nm),
                    plcy_sprt_cn = VALUES(plcy_sprt_cn),
                    sbmsn_dcmnt_cn = VALUES(sbmsn_dcmnt_cn),
                    last_mdfcn_dt = VALUES(last_mdfcn_dt);
            """

            for p in policies:
                await cursor.execute(query, [
                    p.get('plcy_no') or p.get('plcyNo'),
                    p.get('plcy_nm') or p.get('plcyNm'),
                    p.get('plcy_expln_cn') or p.get('plcyExplnCn'),
                    p.get('plcy_kywd_nm') or p.get('plcyKywdNm'),
                    p.get('lclsf_nm') or p.get('lclsfNm'),
                    p.get('mclsf_nm') or p.get('mclsfNm'),
                    p.get('pvsn_inst_group_cd') or p.get('pvsnInstGroupCd'),
                    p.get('plcy_pvsn_mthd_cd') or p.get('plcyPvsnMthdCd'),
                    p.get('plcy_sprt_cn') or p.get('plcySprtCn'),
                    p.get('sprt_scl_cnt') or p.get('sprtSclCnt'),
                    p.get('sprt_scl_lmt_yn') or p.get('sprtSclLmtYn'),
                    p.get('sprt_arvl_seq_yn') or p.get('sprtArvlSeqYn'),
                    p.get('aply_prd_se_cd') or p.get('aplyPrdSeCd'),
                    p.get('aply_ymd') or p.get('aplyYmd'),
                    p.get('biz_prd_se_cd') or p.get('bizPrdSeCd'),
                    p.get('biz_prd_bgng_ymd') or p.get('bizPrdBgngYmd'),
                    p.get('biz_prd_end_ymd') or p.get('bizPrdEndYmd'),
                    p.get('biz_prd_etc_cn') or p.get('bizPrdEtcCn'),
                    p.get('plcy_aply_mthd_cn') or p.get('plcyAplyMthdCn'),
                    p.get('srng_mthd_cn') or p.get('srngMthdCn'),
                    p.get('aply_url_addr') or p.get('aplyUrlAddr'),
                    p.get('sbmsn_dcmnt_cn') or p.get('sbmsnDcmntCn'),
                    p.get('etc_mttr_cn') or p.get('etcMttrCn'),
                    p.get('ref_url_addr1') or p.get('refUrlAddr1'),
                    p.get('ref_url_addr2') or p.get('refUrlAddr2'),
                    p.get('sprt_trgt_min_age') or p.get('sprtTrgtMinAge'),
                    p.get('sprt_trgt_max_age') or p.get('sprtTrgtMaxAge'),
                    p.get('sprt_trgt_age_lmt_yn') or p.get('sprtTrgtAgeLmtYn'),
                    p.get('mrg_stts_cd') or p.get('mrgSttsCd'),
                    p.get('earn_cnd_se_cd') or p.get('earnCndSeCd'),
                    p.get('earn_min_amt') or p.get('earnMinAmt'),
                    p.get('earn_max_amt') or p.get('earnMaxAmt'),
                    p.get('earn_etc_cn') or p.get('earnEtcCn'),
                    p.get('add_aply_qlfc_cnd_cn') or p.get('addAplyQlfcCndCn'),
                    p.get('ptcp_prp_trgt_cn') or p.get('ptcpPrpTrgtCn'),
                    p.get('region') or p.get('region'),
                    p.get('plcy_major_cd') or p.get('plcyMajorCd'),
                    p.get('job_cd') or p.get('jobCd'),
                    p.get('school_cd') or p.get('schoolCd'),
                    p.get('s_biz_cd') or p.get('sBizCd'),
                    p.get('sprvsn_inst_cd_nm') or p.get('sprvsnInstCdNm'),
                    p.get('oper_inst_cd_nm') or p.get('operInstCdNm'),
                    p.get('rgtr_inst_cd_nm') or p.get('rgtrInstCdNm'),
                    p.get('rgtr_up_inst_cd_nm') or p.get('rgtrUpInstCdNm'),
                    p.get('rgtr_hghrk_inst_cd_nm') or p.get('rgtrHghrkInstCdNm'),
                    p.get('inq_cnt') or p.get('inqCnt'),
                    p.get('frst_reg_dt') or p.get('frstRegDt'),
                    p.get('last_mdfcn_dt') or p.get('lastMdfcnDt'),
                ])
            await conn.commit()
            print(f"✅ {len(policies)}건의 정책이 youth_policy_chatbot에 저장됨")
    except Exception as e:
        print(f"❌ DB 저장 오류: {e}")
    finally:
        await conn.ensure_closed()



if __name__ == "__main__":
    import asyncio
    async def test():
        results = await fetch_policies_from_db("창업")
        print(results)
    asyncio.run(test())

