"""handlers/admin_private.py: обработчики команд администратора."""

from aiogram import F, Router, types
from aiogram.filters import Command, or_f, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
import logging
from sqlalchemy.ext.asyncio import AsyncSession

from database.orm_query import (orm_add_question,
                                orm_get_question,
                                orm_delete_question,
                                orm_update_question,
                                orm_get_questions)
from keyboards.reply import get_keyboard
from keyboards.inline import get_callback_btns
from filters.base_filters import ChatTypeFilter, IsAdmin

logger = logging.getLogger(__name__)

admin_router = Router()
admin_router.message.filter(ChatTypeFilter(['private']), IsAdmin())

ADMIN_KB = get_keyboard(
    'Добавить вопрос',
    'Список вопросов',
    placeholder='Выберите действие',
    sizes=(2,),
)


class AddQuestion(StatesGroup):
    display = State()
    prompt = State()
    question_for_change = None
    texts = {
        'AddProduct:name': 'Введите отображаемый текст вопроса заново:',
        'AddProduct:description': 'Введите промпт заново:',
    }


@admin_router.message(Command('admin'))
async def admin_handler(message: types.Message):
    await message.answer('Что вы хотите сделать?', reply_markup=ADMIN_KB)


@admin_router.message(F.text == 'Список вопросов')
async def starring_at_questions(message: types.Message, session: AsyncSession):
    for question in await orm_get_questions(session):
        await message.answer(
            text=(f'<strong>{question.display}</strong>\n{question.prompt}'),
            reply_markup=get_callback_btns(btns={
                'Удалить': f'delete_{question.id}',
                'Изменить': f'change_{question.id}'
            })
        )
    await message.answer('Вот список вопросов: ⏫')


@admin_router.callback_query(F.data.startswith('delete_'))
async def delete_question(callback: types.CallbackQuery,
                          session: AsyncSession):
    question_id = callback.data.split('_')[-1]
    await orm_delete_question(session, int(question_id))
    await callback.answer('Вопрос удалён.')
    await callback.message.answer('Вопрос удалён.')


# Код ниже предназначен для работы с машиной состояний (FSM)


@admin_router.callback_query(StateFilter(None), F.data.startswith('change_'))
async def change_question_callback(
    callback: types.CallbackQuery, state: FSMContext, session: AsyncSession
):
    question_id = callback.data.split('_')[-1]
    question_for_change = await orm_get_question(session, int(question_id))
    AddQuestion.question_for_change = question_for_change
    await callback.answer()
    await callback.message.answer(
        'Введите отображаемый текст вопроса',
        reply_markup=types.ReplyKeyboardRemove()
    )
    await state.set_state(AddQuestion.display)


@admin_router.message(StateFilter(None), F.text == 'Добавить вопрос')
async def add_question(message: types.Message, state: FSMContext):
    await message.answer(
        'Введите отображаемый текст вопроса',
        reply_markup=types.ReplyKeyboardRemove()
    )
    await state.set_state(AddQuestion.display)


# Хендлер отмены и сброса состояния должен располагаться именно здесь,
# после того как встали в состояние номер 1
@admin_router.message(StateFilter('*'), Command('отмена'))
@admin_router.message(StateFilter('*'), F.text.casefold() == 'отмена')
async def cancel_handler(message: types.Message, state: FSMContext) -> None:
    current_state = await state.get_state()
    if current_state is None:
        return
    if AddQuestion.question_for_change:
        AddQuestion.question_for_change = None
    await state.clear()
    await message.answer('Действия отменены', reply_markup=ADMIN_KB)


# Вернутся на шаг назад (на прошлое состояние)
@admin_router.message(StateFilter('*'), Command('назад'))
@admin_router.message(StateFilter('*'), F.text.casefold() == 'назад')
async def back_step_handler(message: types.Message, state: FSMContext) -> None:
    current_state = await state.get_state()
    if current_state == AddQuestion.display:
        await message.answer(
            ('Предыдущего шага нет, либо введите отображаемый текст вопроса, '
             'либо напишите "отмена"')
        )
        return

    previous = None
    for step in AddQuestion.__all_states__:
        if step.state == current_state:
            await state.set_state(previous)
            await message.answer(
                f'Вы вернулись к предыдущему шагу \n{AddQuestion.texts[previous.state]}'
            )
            return
        previous = step


# Ловим данные для состояние display и потом меняем состояние на prompt
@admin_router.message(AddQuestion.display, or_f(F.text, F.text == '.'))
async def add_display(message: types.Message, state: FSMContext):
    if message.text == ".":
        await state.update_data(name=AddQuestion.question_for_change.display)
    else:
        if len(message.text) >= 100:
            await message.answer(
                ('Отображаемый текст вопроса не должен превышать 100 символов.'
                 '\n Введите заново')
            )
            return
        await state.update_data(display=message.text)
    await message.answer('Введите промпт')
    await state.set_state(AddQuestion.prompt)


# обработка некорректного ввода
@admin_router.message(AddQuestion.display)
async def add_display_err(message: types.Message, state: FSMContext):
    await message.answer(('Вы вели недопустимые данные, введите '
                          'отображаемый текст вопроса'))


# Ловим данные для состояние prompt и выходим из состояний
@admin_router.message(AddQuestion.prompt, or_f(F.text, F.text == '.'))
async def add_prompt(message: types.Message, state: FSMContext, session: AsyncSession):
    if message.text == '.':
        await state.update_data(prompt=AddQuestion.question_for_change.prompt)
    else:
        await state.update_data(prompt=message.text)
    data = await state.get_data()
    changed = data['display']
    try:
        if AddQuestion.question_for_change:
            await orm_update_question(session, AddQuestion.question_for_change.id, data)
            logger.info(f'Вопрос {changed} изменён.')
        else:
            await orm_add_question(session, data)
            logger.info(f'Вопрос {changed} добавлен.')
        await message.answer('Вопрос добавлен/изменён', reply_markup=ADMIN_KB)
        await state.clear()
    except Exception as e:
        logger.error(f'Ошибка: {str(e)}')
        await message.answer(
            f'Ошибка: \n{str(e)}\nОбратитесь к разработчику',
            reply_markup=ADMIN_KB,
        )
        await state.clear()
    AddQuestion.question_for_change = None


# обработка некорректного ввода
@admin_router.message(AddQuestion.prompt)
async def add_prompt_err(message: types.Message, state: FSMContext):
    await message.answer('Вы ввели недопустимые данные, введите промпт заново')
