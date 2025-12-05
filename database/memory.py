# from typing import Dict, List

# #사용자별 대화 저장
# USER_MEMORY: Dict[str, List[dict]] = {}

# def get_conversation(user_id: str):
#   return USER_MEMORY.get(user_id, [])

# def add_message(user_id: str, role: str, content: str):
#   if user_id not in USER_MEMORY:
#     USER_MEMORY[user_id] = []
#   USER_MEMORY[user_id].append({"role": role, "content": content})