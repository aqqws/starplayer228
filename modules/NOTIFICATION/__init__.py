# modules/purchase_notifier/__init__.py
import uuid
import time
from datetime import datetime
from playerokapi.enums import EventTypes

PREFIX = "purchase_notifier"
VERSION = "1.1"
NAME = "Purchase Notifier"
DESCRIPTION = "Модуль для уведомлений о покупках товаров в чат"
AUTHORS = "Your Name"
LINKS = ""

# Конфигурация уведомлений
NOTIFICATION_CONFIG = {
    "new_deal_enabled": True,
    "deal_confirmed_enabled": True,
    "deal_sent_enabled": True,
    "deal_rolled_back_enabled": True,
    "custom_messages": {
        "new_deal": "🎉 Спасибо за покупку «{item_name}» за {item_price}₽! Ожидайте выдачи товара.",
        "deal_sent": "✅ Товар «{item_name}» отправлен! Подтвердите получение в сделке.",
        "deal_confirmed": "🌟 Спасибо за подтверждение сделки! Хорошего дня!",
        "deal_rolled_back": "💸 Средства по сделке возвращены. Если есть вопросы - напишите."
    }
}

async def on_new_deal(plbot, event):
    """Уведомление о новой сделке"""
    try:
        if NOTIFICATION_CONFIG["new_deal_enabled"]:
            deal = event.deal
            chat = event.chat
            
            message_text = NOTIFICATION_CONFIG["custom_messages"]["new_deal"].format(
                item_name=deal.item.name,
                item_price=deal.item.price
            )
            
            # Отправляем сообщение в чат
            plbot.send_message(
                chat.id,
                message_text
            )
            
            # Логируем действие
            plbot.logger.info(f"📦 Отправлено уведомление о новой покупке: {deal.item.name}")
            
    except Exception as e:
        plbot.logger.error(f"Ошибка в уведомлении о новой сделке: {e}")

async def on_deal_sent(plbot, event):
    """Уведомление об отправке товара"""
    try:
        if NOTIFICATION_CONFIG["deal_sent_enabled"]:
            deal = event.deal
            chat = event.chat
            
            message_text = NOTIFICATION_CONFIG["custom_messages"]["deal_sent"].format(
                item_name=deal.item.name
            )
            
            plbot.send_message(
                chat.id,
                message_text
            )
            
            plbot.logger.info(f"🚚 Отправлено уведомление об отправке: {deal.item.name}")
            
    except Exception as e:
        plbot.logger.error(f"Ошибка в уведомлении об отправке: {e}")

async def on_deal_confirmed(plbot, event):
    """Уведомление о подтверждении сделки"""
    try:
        if NOTIFICATION_CONFIG["deal_confirmed_enabled"]:
            deal = event.deal
            chat = event.chat
            
            message_text = NOTIFICATION_CONFIG["custom_messages"]["deal_confirmed"]
            
            plbot.send_message(
                chat.id,
                message_text
            )
            
            plbot.logger.info(f"✅ Отправлено уведомление о подтверждении сделки: {deal.item.name}")
            
    except Exception as e:
        plbot.logger.error(f"Ошибка в уведомлении о подтверждении: {e}")

async def on_deal_rolled_back(plbot, event):
    """Уведомление о возврате средств"""
    try:
        if NOTIFICATION_CONFIG["deal_rolled_back_enabled"]:
            deal = event.deal
            chat = event.chat
            
            message_text = NOTIFICATION_CONFIG["custom_messages"]["deal_rolled_back"]
            
            plbot.send_message(
                chat.id,
                message_text
            )
            
            plbot.logger.info(f"💸 Отправлено уведомление о возврате: {deal.item.name}")
            
    except Exception as e:
        plbot.logger.error(f"Ошибка в уведомлении о возврате: {e}")

async def on_deal_status_changed(plbot, event):
    """Обработчик изменения статуса сделки"""
    try:
        deal = event.deal
        
        if deal.status.name == "SENT":
            await on_deal_sent(plbot, event)
        elif deal.status.name == "CONFIRMED":
            await on_deal_confirmed(plbot, event)
        elif deal.status.name == "ROLLED_BACK":
            await on_deal_rolled_back(plbot, event)
            
    except Exception as e:
        plbot.logger.error(f"Ошибка в обработчике статуса сделки: {e}")

# Telegram бот команды для управления уведомлениями
from aiogram import Router, F
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command

router = Router()

# Словарь для хранения состояний пользователей (простая реализация)
user_states = {}

@router.message(Command("notifications"))
async def notifications_command(message: Message):
    """Команда управления уведомлениями"""
    try:
        from tgbot.telegrambot import get_telegram_bot
        telegram_bot = get_telegram_bot()
        if not telegram_bot or message.from_user.id not in getattr(telegram_bot, 'authorized_users', []):
            await message.answer("❌ У вас нет доступа к этой команде.")
            return
        
        # Создаем клавиатуру для управления уведомлениями
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="✅ Новые покупки" if NOTIFICATION_CONFIG["new_deal_enabled"] else "❌ Новые покупки", 
                        callback_data="toggle_new_deal"
                    ),
                    InlineKeyboardButton(
                        text="✅ Отправка" if NOTIFICATION_CONFIG["deal_sent_enabled"] else "❌ Отправка", 
                        callback_data="toggle_deal_sent"
                    )
                ],
                [
                    InlineKeyboardButton(
                        text="✅ Подтверждение" if NOTIFICATION_CONFIG["deal_confirmed_enabled"] else "❌ Подтверждение", 
                        callback_data="toggle_deal_confirmed"
                    ),
                    InlineKeyboardButton(
                        text="✅ Возвраты" if NOTIFICATION_CONFIG["deal_rolled_back_enabled"] else "❌ Возвраты", 
                        callback_data="toggle_deal_rolled_back"
                    )
                ],
                [
                    InlineKeyboardButton(text="📝 Настроить тексты", callback_data="edit_messages"),
                    InlineKeyboardButton(text="📊 Статистика", callback_data="notifications_stats")
                ],
                [InlineKeyboardButton(text="❌ Закрыть", callback_data="close_notifications")]
            ]
        )
        
        status_text = (
            "🔔 **Управление уведомлениями о покупках**\n\n"
            "**Текущие настройки:**\n"
            f"• Новые покупки: {'✅ ВКЛ' if NOTIFICATION_CONFIG['new_deal_enabled'] else '❌ ВЫКЛ'}\n"
            f"• Отправка товара: {'✅ ВКЛ' if NOTIFICATION_CONFIG['deal_sent_enabled'] else '❌ ВЫКЛ'}\n"
            f"• Подтверждение: {'✅ ВКЛ' if NOTIFICATION_CONFIG['deal_confirmed_enabled'] else '❌ ВЫКЛ'}\n"
            f"• Возвраты: {'✅ ВКЛ' if NOTIFICATION_CONFIG['deal_rolled_back_enabled'] else '❌ ВЫКЛ'}\n\n"
            "**Используйте кнопки ниже для управления:**"
        )
        
        await message.answer(status_text, parse_mode="Markdown", reply_markup=keyboard)
        
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

@router.callback_query(F.data.startswith("toggle_"))
async def toggle_notification(callback_query):
    """Включение/выключение типов уведомлений"""
    try:
        notification_type = callback_query.data.replace("toggle_", "")
        
        # Переключаем статус уведомления
        if notification_type == "new_deal":
            NOTIFICATION_CONFIG["new_deal_enabled"] = not NOTIFICATION_CONFIG["new_deal_enabled"]
        elif notification_type == "deal_sent":
            NOTIFICATION_CONFIG["deal_sent_enabled"] = not NOTIFICATION_CONFIG["deal_sent_enabled"]
        elif notification_type == "deal_confirmed":
            NOTIFICATION_CONFIG["deal_confirmed_enabled"] = not NOTIFICATION_CONFIG["deal_confirmed_enabled"]
        elif notification_type == "deal_rolled_back":
            NOTIFICATION_CONFIG["deal_rolled_back_enabled"] = not NOTIFICATION_CONFIG["deal_rolled_back_enabled"]
            
        # Обновляем сообщение
        await callback_query.answer("Настройка обновлена!")
        await notifications_command(callback_query.message)
        
    except Exception as e:
        await callback_query.message.answer(f"❌ Ошибка: {str(e)}")

@router.callback_query(F.data == "edit_messages")
async def edit_messages_callback(callback_query):
    """Редактирование текстов уведомлений"""
    try:
        messages_text = (
            "📝 **Текущие тексты уведомлений:**\n\n"
            f"**Новая покупка:**\n`{NOTIFICATION_CONFIG['custom_messages']['new_deal']}`\n\n"
            f"**Отправка товара:**\n`{NOTIFICATION_CONFIG['custom_messages']['deal_sent']}`\n\n"
            f"**Подтверждение:**\n`{NOTIFICATION_CONFIG['custom_messages']['deal_confirmed']}`\n\n"
            f"**Возврат:**\n`{NOTIFICATION_CONFIG['custom_messages']['deal_rolled_back']}`\n\n"
            "**Для изменения текстов:**\n"
            "Отредактируйте файл конфигурации модуля."
        )
        
        await callback_query.message.answer(messages_text, parse_mode="Markdown")
        await callback_query.answer()
        
    except Exception as e:
        await callback_query.message.answer(f"❌ Ошибка: {str(e)}")

@router.callback_query(F.data == "notifications_stats")
async def notifications_stats_callback(callback_query):
    """Статистика уведомлений"""
    try:
        stats_text = (
            "📊 **Статистика уведомлений**\n\n"
            "**Модуль активно отслеживает:**\n"
            "• Новые сделки (NEW_DEAL)\n"
            "• Изменения статусов сделок\n"
            "• Подтверждения покупок\n"
            "• Возвраты средств\n\n"
            "**Уведомления отправляются:**\n"
            "• Прямо в чат с покупателем\n"
            "• Автоматически при смене статусов\n"
            "• С кастомными текстами\n\n"
            "⚡ **Модуль работает в реальном времени!**"
        )
        
        await callback_query.message.answer(stats_text, parse_mode="Markdown")
        await callback_query.answer()
        
    except Exception as e:
        await callback_query.message.answer(f"❌ Ошибка: {str(e)}")

@router.callback_query(F.data == "close_notifications")
async def close_notifications_callback(callback_query):
    """Закрытие управления уведомлениями"""
    try:
        await callback_query.answer("Управление закрыто")
        await callback_query.message.delete()
    except Exception as e:
        await callback_query.message.answer(f"❌ Ошибка: {str(e)}")

@router.message(Command("test_notification"))
async def test_notification_command(message: Message):
    """Тестовая команда для проверки уведомлений"""
    try:
        from tgbot.telegrambot import get_telegram_bot
        telegram_bot = get_telegram_bot()
        if not telegram_bot or message.from_user.id not in getattr(telegram_bot, 'authorized_users', []):
            await message.answer("❌ У вас нет доступа к этой команде.")
            return
        
        test_text = (
            "🔔 **Тестовое уведомление**\n\n"
            "Если бы это была реальная покупка, в чат было бы отправлено:\n\n"
            f"**Новая покупка:**\n`{NOTIFICATION_CONFIG['custom_messages']['new_deal']}`\n\n"
            f"**Отправка:**\n`{NOTIFICATION_CONFIG['custom_messages']['deal_sent']}`\n\n"
            f"**Подтверждение:**\n`{NOTIFICATION_CONFIG['custom_messages']['deal_confirmed']}`\n\n"
            "⚡ **Модуль готов к работе!**"
        )
        
        await message.answer(test_text, parse_mode="Markdown")
        
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

@router.message(Command("set_new_deal_msg"))
async def set_new_deal_message(message: Message):
    """Установка нового сообщения для уведомления о покупке"""
    try:
        from tgbot.telegrambot import get_telegram_bot
        telegram_bot = get_telegram_bot()
        if not telegram_bot or message.from_user.id not in getattr(telegram_bot, 'authorized_users', []):
            await message.answer("❌ У вас нет доступа к этой команде.")
            return
        
        # Устанавливаем состояние ожидания нового сообщения
        user_states[message.from_user.id] = "waiting_new_deal_msg"
        
        await message.answer(
            "📝 **Установка текста для новых покупок**\n\n"
            "Отправьте новый текст сообщения. Используйте переменные:\n"
            "• `{item_name}` - название товара\n"
            "• `{item_price}` - цена товара\n\n"
            "**Текущий текст:**\n"
            f"`{NOTIFICATION_CONFIG['custom_messages']['new_deal']}`\n\n"
            "Отправьте новый текст или 'отмена' для отмены."
        )
        
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

@router.message(Command("set_sent_msg"))
async def set_sent_message(message: Message):
    """Установка нового сообщения для уведомления об отправке"""
    try:
        from tgbot.telegrambot import get_telegram_bot
        telegram_bot = get_telegram_bot()
        if not telegram_bot or message.from_user.id not in getattr(telegram_bot, 'authorized_users', []):
            await message.answer("❌ У вас нет доступа к этой команде.")
            return
        
        user_states[message.from_user.id] = "waiting_sent_msg"
        
        await message.answer(
            "📝 **Установка текста для отправки товара**\n\n"
            "Отправьте новый текст сообщения. Используйте переменные:\n"
            "• `{item_name}` - название товара\n\n"
            "**Текущий текст:**\n"
            f"`{NOTIFICATION_CONFIG['custom_messages']['deal_sent']}`\n\n"
            "Отправьте новый текст или 'отмена' для отмены."
        )
        
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

@router.message(F.text)
async def handle_message_input(message: Message):
    """Обработка ввода текстовых сообщений"""
    try:
        user_id = message.from_user.id
        if user_id not in user_states:
            return
            
        user_state = user_states[user_id]
        text = message.text.strip()
        
        if text.lower() == 'отмена':
            del user_states[user_id]
            await message.answer("❌ Изменение текста отменено.")
            return
            
        if user_state == "waiting_new_deal_msg":
            NOTIFICATION_CONFIG['custom_messages']['new_deal'] = text
            del user_states[user_id]
            await message.answer("✅ Текст для новых покупок обновлен!")
            
        elif user_state == "waiting_sent_msg":
            NOTIFICATION_CONFIG['custom_messages']['deal_sent'] = text
            del user_states[user_id]
            await message.answer("✅ Текст для отправки товара обновлен!")
            
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

def on_module_connected(module):
    from logging import getLogger
    from colorama import Fore
    logger = getLogger("universal.modules")
    logger.info(f"{Fore.GREEN}Модуль уведомлений о покупках подключен")

def on_module_enabled(module):
    from logging import getLogger
    from colorama import Fore
    logger = getLogger("universal.modules")
    logger.info(f"{Fore.GREEN}Модуль уведомлений о покупках включен")

def on_module_disabled(module):
    from logging import getLogger
    from colorama import Fore
    logger = getLogger("universal.modules")
    logger.info(f"{Fore.YELLOW}Модуль уведомлений о покупках выключен")

# Обработчики событий Playerok
PLAYEROK_EVENT_HANDLERS = {
    EventTypes.NEW_DEAL: [on_new_deal],
    EventTypes.DEAL_STATUS_CHANGED: [on_deal_status_changed],
    EventTypes.ITEM_SENT: [on_deal_sent],
    EventTypes.DEAL_CONFIRMED: [on_deal_confirmed],
    EventTypes.DEAL_ROLLED_BACK: [on_deal_rolled_back]
}

# Обработчики событий бота
BOT_EVENT_HANDLERS = {
    "ON_MODULE_CONNECTED": [on_module_connected],
    "ON_MODULE_ENABLED": [on_module_enabled],
    "ON_MODULE_DISABLED": [on_module_disabled]
}

# Роутеры Telegram бота
TELEGRAM_BOT_ROUTERS = [router]
