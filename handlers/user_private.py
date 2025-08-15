"""handlers/admin_private.py: обработчики команд пользователя."""

import os

from aiogram import F, types, Router
from aiogram.filters import CommandStart, Command, or_f
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import FSInputFile
from sqlalchemy.ext.asyncio import AsyncSession

from common.stickers_id import STICKERS
from database.orm_query import orm_get_questions
from filters.base_filters import ChatTypeFilter
from keyboards.inline import get_callback_btns_query
from keyboards.reply import get_keyboard
from logic.llm_query import get_answer

user_private_router = Router()
user_private_router.message.filter(ChatTypeFilter(['private']))


class UserState(StatesGroup):
    wait = State()


@user_private_router.message(CommandStart())
async def start_cmd(message: types.Message):
    await message.answer_sticker(STICKERS['hello'])
    await message.answer(
        (f'Инквизитор готов уделить вам немного своего времени. '
         'Нажмите на кнопку или введите команду /question'),
        reply_markup=get_keyboard(
            ('Вопрошаю, отче!'),
            placeholder='Помни о высшей цели',
            sizes=(1, )
        ),
    )


@user_private_router.message(or_f(Command('question'),
                                  (F.text.lower().startswith('вопро'))))
async def question_cmd(message: types.Message, session: AsyncSession):
    btns = {}
    for question in await orm_get_questions(session):
        btns[question.display] = '*_' + str(question.id)
    await message.answer(
        text=(('<strong>Выберите то, что вас интересует, и примите '
               'последствия своего выбора.</strong>')),
        reply_markup=get_callback_btns_query(btns=btns)
    )


@user_private_router.message(UserState.wait)
async def you_should_wait(message: types.Message):
    await message.answer('Подождите, инквизитор размышляет над ответом.')


@user_private_router.callback_query(F.data.startswith('*'))
async def response_to_question(callback: types.CallbackQuery,
                               session: AsyncSession,
                               state: FSMContext):
    await state.set_state(UserState.wait)
    question_id = callback.data.split('_')[-1]
    image_path = await get_answer(int(question_id),
                                  int(callback.message.from_user.id),
                                  session)
    await callback.answer('Вопрос отправлен', cache_time=200)
    if image_path.startswith('err'):
        await callback.message.answer(('Проводится дознание. '
                                       'Инквизитор временно недоступен, '
                                       'обратитесь позже.'))
    else:
        answer_image = FSInputFile(image_path)
        await callback.message.answer_photo(answer_image)
        os.remove(image_path)
    await state.clear()


@user_private_router.message(F.sticker)
async def some_sticker(message: types.Message):
    await message.answer_sticker(STICKERS['response'])


@user_private_router.message((F.text.lower().contains('экстерминатус')) | (F.text.lower().contains('exterminatus')))
async def final_message(message: types.Message):
    await message.answer_sticker(STICKERS['exterminatus'])
