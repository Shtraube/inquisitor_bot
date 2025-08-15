"""logic/llm_query.py: обращение к LLM для получения ответа на вопрос."""

import json
import logging
from random import choice
import textwrap
import os

from openai import AsyncOpenAI
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy.ext.asyncio import AsyncSession

from database.orm_query import orm_get_question

logger = logging.getLogger(__name__)

# создание клиента open ai
ai_client = AsyncOpenAI(base_url='https://openrouter.ai/api/v1',
                        api_key=os.getenv('API_KEY'),)

# загрузка личности бота
with open('personality.json', 'r', encoding='utf-8') as personality:
    personality_data = json.load(personality)
    personality = personality_data['personality']
    mood = personality_data['mood']


async def get_answer(question_id: int,
                     user_id: int,
                     session: AsyncSession) -> str:
    question = await orm_get_question(session, question_id)

    try:
        current_mood = choice(mood)
        compiled_question = (personality + ' ' + current_mood +
                             ' Вопрос: ' + question.prompt)
        text_answer = await ai_client.chat.completions.create(
            model="deepseek/deepseek-chat-v3-0324",
            messages=[
                {'role': 'user',
                 'content': compiled_question}
            ]
        )
        wrapped_answer = textwrap.wrap(text=text_answer.choices[0].message.content,
                                       width=50)
        text = '\n'.join(wrapped_answer)

        with Image.open('base_img.png') as base_img:
            draw = ImageDraw.Draw(base_img)
            font = ImageFont.truetype('garamond_bold.ttf', size=26)
            x, y = 135, 150
            draw.multiline_text((x, y), text, fill='black', font=font, spacing=8, align='center')
            new_file_name = 'output' + str(user_id) + '.png'
            base_img.save(new_file_name)

    except Exception as e:
        logger.error(f'Произошла непредвиденная ошибка {str(e)}')
        return f'err: Произошла непредвиденная ошибка {str(e)}'

    logger.info((f'Пользователь с id {user_id} получил ответ '
                 f'на вопрос {question.display}'))
    return new_file_name
