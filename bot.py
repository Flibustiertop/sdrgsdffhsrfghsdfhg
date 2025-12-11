import asyncio
import logging
from typing import Dict
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, BotCommand
from config import BOT_TOKEN, CHANNEL_ID, ADMIN_IDS

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Хранилище постов, ожидающих модерации
# Формат: {post_id: {"user_id": int, "username": str, "text": str, "message_id": int}}
pending_posts: Dict[int, dict] = {}
post_id_counter = 1


def is_admin(user_id: int) -> bool:
    """Проверка, является ли пользователь администратором"""
    return user_id in ADMIN_IDS if ADMIN_IDS else False


@dp.message(Command("start"))
async def cmd_start(message: Message):
    """Обработчик команды /start"""
    await message.answer(
        "👋 Привет! Я бот для модерации постов.\n\n"
        "📝 Отправь мне текст поста, и я передам его на модерацию администратору.\n\n"
        "После проверки пост будет опубликован в канале."
    )


@dp.message(Command("help"))
async def cmd_help(message: Message):
    """Обработчик команды /help"""
    help_text = (
        "📖 Справка по использованию бота:\n\n"
        "/start - начать работу с ботом\n"
        "/help - показать эту справку\n\n"
        "Просто отправь мне текст поста, и я передам его на модерацию."
    )
    if is_admin(message.from_user.id):
        help_text += "\n\n🔐 Админ-команды:\n/posts - посмотреть все посты на модерации"
    await message.answer(help_text)


@dp.message(Command("posts"))
async def cmd_posts(message: Message):
    """Показать все посты на модерации (только для админов)"""
    if not is_admin(message.from_user.id):
        await message.answer("❌ У вас нет прав администратора.")
        return
    
    if not pending_posts:
        await message.answer("✅ Нет постов, ожидающих модерации.")
        return
    
    await message.answer(f"📋 Всего постов на модерации: {len(pending_posts)}")


@dp.message(F.text)
async def handle_text_message(message: Message):
    """Обработчик текстовых сообщений"""
    global post_id_counter
    
    # Если сообщение от админа и содержит команду модерации, пропускаем
    if message.text.startswith('/'):
        return
    
    user_id = message.from_user.id
    username = message.from_user.username or message.from_user.first_name or "Неизвестно"
    text = message.text
    
    # Создаем запись о посте
    post_id = post_id_counter
    post_id_counter += 1
    
    pending_posts[post_id] = {
        "user_id": user_id,
        "username": username,
        "text": text,
        "message_id": message.message_id
    }
    
    # Сообщение пользователю
    await message.answer(
        "✅ Ваш пост отправлен на модерацию!\n"
        f"📝 ID поста: {post_id}\n\n"
        "Администратор проверит ваш пост и примет решение о публикации."
    )
    
    # Уведомление администраторам
    if ADMIN_IDS:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Принять", callback_data=f"approve_{post_id}"),
                InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_{post_id}")
            ]
        ])
        
        admin_message = (
            f"📨 Новый пост на модерацию!\n\n"
            f"🆔 ID: {post_id}\n"
            f"👤 От: @{username} (ID: {user_id})\n\n"
            f"📝 Текст поста:\n\n{text}"
        )
        
        for admin_id in ADMIN_IDS:
            try:
                await bot.send_message(
                    admin_id,
                    admin_message,
                    reply_markup=keyboard
                )
            except Exception as e:
                logger.error(f"Ошибка отправки сообщения админу {admin_id}: {e}")
    else:
        logger.warning("Список администраторов пуст! Добавьте ADMIN_IDS в config.py")


@dp.message(F.photo)
async def handle_photo_message(message: Message):
    """Обработчик сообщений с фото"""
    global post_id_counter
    
    user_id = message.from_user.id
    username = message.from_user.username or message.from_user.first_name or "Неизвестно"
    caption = message.caption or "Без текста"
    
    # Создаем запись о посте
    post_id = post_id_counter
    post_id_counter += 1
    
    pending_posts[post_id] = {
        "user_id": user_id,
        "username": username,
        "text": caption,
        "message_id": message.message_id,
        "photo_id": message.photo[-1].file_id  # Берем фото наибольшего размера
    }
    
    await message.answer(
        "✅ Ваш пост с фото отправлен на модерацию!\n"
        f"📝 ID поста: {post_id}\n\n"
        "Администратор проверит ваш пост и примет решение о публикации."
    )
    
    # Уведомление администраторам
    if ADMIN_IDS:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Принять", callback_data=f"approve_{post_id}"),
                InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_{post_id}")
            ]
        ])
        
        admin_message = (
            f"📨 Новый пост с фото на модерацию!\n\n"
            f"🆔 ID: {post_id}\n"
            f"👤 От: @{username} (ID: {user_id})\n\n"
            f"📝 Текст: {caption}"
        )
        
        for admin_id in ADMIN_IDS:
            try:
                await bot.send_photo(
                    admin_id,
                    photo=message.photo[-1].file_id,
                    caption=admin_message,
                    reply_markup=keyboard
                )
            except Exception as e:
                logger.error(f"Ошибка отправки фото админу {admin_id}: {e}")


@dp.callback_query(F.data.startswith("approve_"))
async def approve_post(callback: CallbackQuery):
    """Обработчик принятия поста"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ У вас нет прав администратора.", show_alert=True)
        return
    
    post_id = int(callback.data.split("_")[1])
    
    if post_id not in pending_posts:
        await callback.answer("❌ Пост не найден.", show_alert=True)
        return
    
    post = pending_posts[post_id]
    
    try:
        # Публикуем пост в канал
        if "photo_id" in post:
            # Пост с фото
            await bot.send_photo(
                CHANNEL_ID,
                photo=post["photo_id"],
                caption=post["text"]
            )
        else:
            # Текстовый пост
            await bot.send_message(
                CHANNEL_ID,
                post["text"]
            )
        
        # Уведомляем автора
        try:
            await bot.send_message(
                post["user_id"],
                f"✅ Ваш пост (ID: {post_id}) был одобрен и опубликован в канале!"
            )
        except Exception as e:
            logger.error(f"Ошибка отправки уведомления автору: {e}")
        
        # Удаляем пост из списка ожидающих
        del pending_posts[post_id]
        
        await callback.answer("✅ Пост опубликован!", show_alert=True)
        await callback.message.edit_text(
            callback.message.text + "\n\n✅ ОДОБРЕН И ОПУБЛИКОВАН",
            reply_markup=None
        )
        
    except Exception as e:
        logger.error(f"Ошибка публикации поста: {e}")
        await callback.answer(f"❌ Ошибка при публикации: {e}", show_alert=True)


@dp.callback_query(F.data.startswith("reject_"))
async def reject_post(callback: CallbackQuery):
    """Обработчик отклонения поста"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ У вас нет прав администратора.", show_alert=True)
        return
    
    post_id = int(callback.data.split("_")[1])
    
    if post_id not in pending_posts:
        await callback.answer("❌ Пост не найден.", show_alert=True)
        return
    
    post = pending_posts[post_id]
    
    # Уведомляем автора
    try:
        await bot.send_message(
            post["user_id"],
            f"❌ Ваш пост (ID: {post_id}) был отклонен администратором."
        )
    except Exception as e:
        logger.error(f"Ошибка отправки уведомления автору: {e}")
    
    # Удаляем пост из списка ожидающих
    del pending_posts[post_id]
    
    await callback.answer("❌ Пост отклонен", show_alert=True)
    await callback.message.edit_text(
        callback.message.text + "\n\n❌ ОТКЛОНЕН",
        reply_markup=None
    )


async def set_bot_commands():
    """Установка меню команд бота"""
    commands = [
        BotCommand(command="start", description="🚀 Начать работу с ботом"),
        BotCommand(command="help", description="📖 Справка по использованию"),
    ]
    
    # Если есть админы, добавляем админ-команду
    if ADMIN_IDS:
        commands.append(
            BotCommand(command="posts", description="📋 Посты на модерации (только для админов)")
        )
    
    await bot.set_my_commands(commands)
    logger.info("Меню команд установлено")


async def main():
    """Главная функция запуска бота"""
    logger.info("Запуск бота...")
    logger.info(f"Канал: {CHANNEL_ID}")
    logger.info(f"Администраторы: {ADMIN_IDS}")
    
    # Проверка настроек
    if not ADMIN_IDS:
        logger.warning("⚠️  ВНИМАНИЕ: Список ADMIN_IDS пуст! Добавьте ID администраторов в config.py")
    
    # Установка меню команд
    try:
        await set_bot_commands()
    except Exception as e:
        logger.error(f"Ошибка установки команд: {e}")
    
    # Запуск polling
    logger.info("Бот запущен и ожидает сообщения...")
    await dp.start_polling(bot, skip_updates=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен")

