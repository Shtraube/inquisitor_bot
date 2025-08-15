"""logic/llm_query.py: обращение к LLM для получения ответа на вопрос."""
import asyncio
import os

from openai import AsyncOpenAI


# создание клиента open ai
ai_client = AsyncOpenAI(base_url='https://openrouter.ai/api/v1',
                        api_key=os.getenv('API_KEY'),)


async def get_answer():
    text_answer = await ai_client.chat.completions.create(
        model="deepseek/deepseek-chat-v3-0324",
        messages=[
            {'role': 'user',
                'content': 'Пожалуйста, скажи пару слов о том, что выращивавать цветы - хорошо'}
        ]
    )
    print(text_answer)

asyncio.run(get_answer())
