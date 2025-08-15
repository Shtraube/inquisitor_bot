"""bot_app.py: стартовый скрипт бота."""

import asyncio
import json
import logging
import logging.config
import os
import sys
from typing import Tuple

from aiogram import Bot, Dispatcher, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv())

from common.bot_commands_list import private
from database.engine import create_db, drop_db, session_maker
from handlers.user_private import user_private_router
from handlers.admin_private import admin_router
from middlewares.db import DataBaseSession

# Инициализация и настройка логгера
logging.config.fileConfig('logging.conf', disable_existing_loggers=False)
logger = logging.getLogger(__name__)

# Чтение переменных окружения.
ENV_VARIABLES = {
    'TOKEN': os.getenv('TOKEN'),
    'DB_URL': os.getenv('DB_URL'),
    'API_KEY': os.getenv('API_KEY'),
    'ADMIN_ID': os.getenv('ADMIN_ID'),
}


def check_env(ENV_VARIABLES: dict) -> bool:
    """Функция проверки наличия переменных окружения."""
    for name, value in ENV_VARIABLES.items():
        if value is None:
            logger.critical(
                f'Отсутствует переменная окружения {name}'
                )
            return False
    return True


def load_personality() -> Tuple[bool, dict]:
    """Функция чтения настроек личности бота."""
    try:
        with open('personality.json', 'r', encoding='utf-8') as personality:
            personality_data = json.load(personality)
            if personality_data.get('personality') is None:
                return False, {}
            elif personality_data.get('mood') is None:
                return False, {}
            else:
                return True, personality_data
    except Exception:
        return False, {}


default = DefaultBotProperties(parse_mode=ParseMode.HTML)
bot = Bot(token=ENV_VARIABLES['TOKEN'], default=default)

dp = Dispatcher()
dp.include_router(user_private_router)
dp.include_router(admin_router)


async def on_startup(bot):
    run_param = False
    if run_param:
        await drop_db()
    await create_db()


async def on_shutdown(bot):
    logger.info('Завершение работы.')


async def main():
    if not check_env(ENV_VARIABLES):
        sys.exit()
    result, PERSONALITY_DATA = load_personality()
    if not result:
        logger.critical('Файл настроек личности бота отсутствует либо '
                        'не содержит ожидаемые данные.')
        sys.exit()

    try:
        dp.startup.register(on_startup)
        dp.shutdown.register(on_shutdown)
        dp.update.middleware(DataBaseSession(session_pool=session_maker))
        await bot.delete_my_commands(scope=types.BotCommandScopeAllPrivateChats())
        await bot.delete_webhook(drop_pending_updates=True)
        await bot.set_my_commands(
            commands=private,
            scope=types.BotCommandScopeAllPrivateChats()
        )
        logger.info('Бот запущен.')
        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types()
        )
    except Exception:
        logger.critical('Непредвиденная ошибка. Работа прекращена.')
        sys.exit()


if __name__ == '__main__':
    asyncio.run(main())
