"""Xử lý im lặng và tự động kết thúc hội thoại (Bài nâng cao D).

Lần im lặng 1 (sau ``IDLE_TIMEOUT_SECS`` giây): hỏi thăm người dùng.
Lần im lặng 2 liên tiếp: chào tạm biệt và phát tín hiệu kết thúc phiên.
Khi người dùng nói lại: bộ đếm tự đặt về 0.
"""

from __future__ import annotations

IDLE_PROMPTS = {
    "vi": "Bạn còn câu hỏi nào khác không?",
    "en": "Do you have any other questions?",
}


class IdlePromptController:
    def __init__(self, agent_name: str, language: str = "vi", max_prompts: int = 1):
        self.agent_name = agent_name
        self.language = language
        self.max_prompts = max(1, max_prompts)
        self.idle_count = 0

    def on_user_activity(self) -> None:
        self.idle_count = 0

    def on_idle(self) -> tuple[str, bool]:
        """Trả về ``(câu_nói, should_end)`` khi hết thời gian chờ im lặng."""
        self.idle_count += 1
        if self.idle_count <= self.max_prompts:
            prompt = IDLE_PROMPTS.get(self.language, IDLE_PROMPTS["en"])
            return prompt, False
        if self.language == "vi":
            goodbye = (
                f"Cảm ơn bạn đã trò chuyện cùng {self.agent_name}. "
                "Chào tạm biệt và hẹn gặp lại bạn nhé!"
            )
        else:
            goodbye = f"Thank you for talking with {self.agent_name}. Goodbye!"
        return goodbye, True
