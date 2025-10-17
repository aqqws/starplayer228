# modules/username_notifier/__init__.py
import uuid
import re
import requests
import json
import time
import os
from playerokapi.enums import EventTypes

PREFIX = "username_notifier"
VERSION = "1.6"
NAME = "Username Notifier + Fragment Stars Buyer"
DESCRIPTION = "Модуль для уведомлений о username и покупки звезд на Fragment"
AUTHORS = "Your Name"
LINKS = ""

# Конфигурационный файл для модуля
MODULE_CONFIG_PATH = "modules/username_notifier/config.json"

class FragmentAPI:
    BASE_URL = "https://fragment.com/api"
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/json',
            'Content-Type': 'application/json'
        })
    
    def buy_stars(self, username, amount, ton_wallet_private_key):
        """Покупка звезд для username на Fragment"""
        try:
            clean_username = username.lstrip('@')
            
            # Данные для покупки звезд
            purchase_data = {
                "username": clean_username,
                "amount": amount,
                "private_key": ton_wallet_private_key,
                "network": "mainnet"
            }
            
            url = f"{self.BASE_URL}/purchase/stars"
            response = self.session.post(url, json=purchase_data)
            
            if response.status_code == 200:
                return response.json()
            else:
                print(f"Purchase failed: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            print(f"Error buying stars: {e}")
            return None
    
    def get_star_price(self, amount=1):
        """Получение цены звезд"""
        base_price_per_star = 0.1  # TON за 1 звезду
        return base_price_per_star * amount

fragment_api = FragmentAPI()

def load_module_config():
    """Загрузка конфигурации модуля"""
    default_config = {
        "ton_private_key": "",
        "auto_buy_enabled": True,
        "max_stars_per_purchase": 100
    }
    
    try:
        os.makedirs(os.path.dirname(MODULE_CONFIG_PATH), exist_ok=True)
        if os.path.exists(MODULE_CONFIG_PATH):
            with open(MODULE_CONFIG_PATH, 'r', encoding='utf-8') as f:
                config = json.load(f)
                # Обновляем конфиг новыми полями если нужно
                for key, value in default_config.items():
                    if key not in config:
                        config[key] = value
                return config
        else:
            # Создаем файл с конфигом по умолчанию
            with open(MODULE_CONFIG_PATH, 'w', encoding='utf-8') as f:
                json.dump(default_config, f, indent=4, ensure_ascii=False)
            return default_config
    except Exception as e:
        print(f"Error loading module config: {e}")
        return default_config

def save_module_config(config):
    """Сохранение конфигурации модуля"""
    try:
        with open(MODULE_CONFIG_PATH, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=4, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"Error saving module config: {e}")
        return False

def get_ton_private_key():
    """Получение TON приватного ключа из конфига"""
    config = load_module_config()
    return config.get("ton_private_key", "")

async def on_new_message(plbot, event):
    """
    Обработчик новых сообщений от пользователей Playerok
    """
    try:
        from tgbot.telegrambot import get_telegram_bot, get_telegram_bot_loop
        import asyncio
        
        message = event.message
        chat = event.chat
        
        # Пропускаем сообщения от самого бота и системные сообщения
        if (message.user is None or 
            message.user.username == plbot.playerok_account.username or
            message.user.username in ["Playerok.com", "Поддержка"]):
            return
        
        # Получаем username пользователя
        username = message.user.username
        
        # Ищем username-ы в тексте сообщения
        telegram_bot = get_telegram_bot()
        if not telegram_bot:
            return
            
        config = plbot.config
        signed_users = config["telegram"]["bot"]["signed_users"]
        
        # Получаем информацию о товаре из сделки (если есть)
        item_name = ""
        stars_to_buy = 0
        
        # Ищем количество звезд в названии товара (с поддержкой STARS)
        if hasattr(message, 'deal') and message.deal and message.deal.item:
            item_name = message.deal.item.name
            
            # Поиск количества звезд - поддерживает разные форматы
            stars_match = re.search(r'(\d+)\s*(?:звезд[ы]?|stars|STARS|⭐|🌟)', item_name, re.IGNORECASE)
            if stars_match:
                stars_to_buy = int(stars_match.group(1))
            else:
                # Если явного указания нет, но есть слово STARS - покупаем 1 звезду по умолчанию
                if re.search(r'STARS', item_name, re.IGNORECASE):
                    stars_to_buy = 1
        
        if message.text:
            usernames = re.findall(r'@[a-zA-Z0-9_]{5,32}', message.text)
            
            for user_id in signed_users:
                try:
                    if usernames:
                        # Отправляем username-ы отдельным сообщением
                        usernames_text = ", ".join(set(usernames))
                        username_notification = (
                            f"🔍 **Найдены username-ы:**\n"
                            f"{usernames_text}\n"
                            f"**От:** @{username}"
                        )
                        
                        await telegram_bot.send_message(
                            user_id,
                            username_notification,
                            parse_mode="Markdown"
                        )
                        
                        # Обрабатываем каждый username для покупки звезд
                        for found_username in set(usernames):
                            await buy_stars_for_username(
                                plbot, 
                                telegram_bot, 
                                user_id, 
                                found_username, 
                                username, 
                                chat.id, 
                                stars_to_buy,
                                item_name
                            )
                        
                        # Отправляем полное сообщение
                        full_message_notification = (
                            f"👤 **Полное сообщение от @{username}**\n"
                            f"**Текст:** {message.text}\n"
                            f"**Чат ID:** `{chat.id}`"
                        )
                        
                        await telegram_bot.send_message(
                            user_id,
                            full_message_notification,
                            parse_mode="Markdown"
                        )
                        
                    else:
                        # Если username-ов нет, отправляем обычное уведомление
                        notification_text = (
                            f"👤 **Новое сообщение от пользователя**\n"
                            f"**Username:** @{username}\n"
                            f"**Сообщение:** {message.text}\n"
                            f"**Чат ID:** `{chat.id}`"
                        )
                        
                        await telegram_bot.send_message(
                            user_id,
                            notification_text,
                            parse_mode="Markdown"
                        )
                        
                except Exception as e:
                    plbot.logger.error(f"Ошибка отправки уведомления пользователю {user_id}: {e}")
                    
        else:
            # Если сообщение без текста
            for user_id in signed_users:
                try:
                    notification_text = (
                        f"👤 **Новое сообщение от пользователя**\n"
                        f"**Username:** @{username}\n"
                        f"**Сообщение:** 📎 Вложение\n"
                        f"**Чат ID:** `{chat.id}`"
                    )
                    
                    await telegram_bot.send_message(
                        user_id,
                        notification_text,
                        parse_mode="Markdown"
                    )
                except Exception as e:
                    plbot.logger.error(f"Ошибка отправки уведомления пользователю {user_id}: {e}")
        
    except Exception as e:
        plbot.logger.error(f"Ошибка в модуле Username Notifier: {e}")

async def buy_stars_for_username(plbot, telegram_bot, user_id, found_username, sender_username, chat_id, stars_to_buy, item_name):
    """Покупка звезд для username на Fragment"""
    try:
        status_info = ""
        
        # Получаем TON приватный ключ из конфига
        ton_private_key = get_ton_private_key()
        
        # Покупаем звезды если указано количество
        if stars_to_buy > 0:
            if ton_private_key:
                # Покупаем звезды
                purchase_result = fragment_api.buy_stars(
                    found_username, 
                    stars_to_buy, 
                    ton_private_key
                )
                
                if purchase_result and purchase_result.get('success'):
                    status_info = (
                        f"**✅ УСПЕШНАЯ ПОКУПКА**\n"
                        f"**Username:** {found_username}\n"
                        f"**⭐ Куплено звезд:** {stars_to_buy}\n"
                        f"**💎 Транзакция:** `{purchase_result.get('transaction_hash', 'N/A')}`\n"
                    )
                else:
                    star_price = fragment_api.get_star_price(stars_to_buy)
                    status_info = (
                        f"**❌ ОШИБКА ПОКУПКИ**\n"
                        f"**Username:** {found_username}\n"
                        f"**⭐ Запрошено звезд:** {stars_to_buy}\n"
                        f"**💲 Примерная стоимость:** {star_price} TON\n"
                        f"**Ошибка:** Не удалось выполнить покупку\n"
                    )
            else:
                star_price = fragment_api.get_star_price(stars_to_buy)
                status_info = (
                    f"**⚠️ TON КЛЮЧ НЕ НАСТРОЕН**\n"
                    f"**Username:** {found_username}\n"
                    f"**⭐ Звезд для покупки:** {stars_to_buy}\n"
                    f"**💲 Стоимость:** ~{star_price} TON\n"
                    f"**Действие:** Используйте /ton_help для инструкции\n"
                )
        else:
            # Если звезд для покупки нет
            status_info = (
                f"**📋 ИНФОРМАЦИЯ**\n"
                f"**Username:** {found_username}\n"
                f"**⭐ Звезд для покупки:** 0\n"
                f"**Статус:** Товар не содержит указание количества звезд\n"
            )
        
        # Формируем уведомление о покупке
        purchase_notification = (
            f"⭐ **Fragment Stars Purchase** ⭐\n"
            f"{status_info}"
            f"**Товар:** {item_name or 'N/A'}\n"
            f"**От покупателя:** @{sender_username}\n"
            f"**Чат:** `{chat_id}`"
        )
        
        await telegram_bot.send_message(
            user_id,
            purchase_notification,
            parse_mode="Markdown"
        )
        
    except Exception as e:
        plbot.logger.error(f"Ошибка покупки звезд для {found_username}: {e}")
        
        # Отправляем уведомление об ошибке
        error_notification = (
            f"❌ **ОШИБКА ПОКУПКИ**\n"
            f"**Username:** {found_username}\n"
            f"**Ошибка:** {str(e)}\n"
            f"**От:** @{sender_username}"
        )
        
        try:
            await telegram_bot.send_message(
                user_id,
                error_notification,
                parse_mode="Markdown"
            )
        except:
            pass

# Telegram бот команды
from aiogram import Router, F
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command

router = Router()

@router.message(Command("set_ton_key"))
async def set_ton_key_command(message: Message):
    """Команда для установки TON приватного ключа"""
    try:
        # Проверяем авторизацию пользователя
        from tgbot.telegrambot import get_telegram_bot
        telegram_bot = get_telegram_bot()
        if not telegram_bot or message.from_user.id not in telegram_bot.authorized_users:
            await message.answer("❌ У вас нет доступа к этой команде.")
            return
        
        # Создаем клавиатуру для отмены
        keyboard = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="❌ Отмена")]],
            resize_keyboard=True,
            one_time_keyboard=True
        )
        
        await message.answer(
            "🔑 **Настройка TON приватного ключа**\n\n"
            "Отправьте ваш TON приватный ключ в следующем сообщении.\n\n"
            "⚠️ **Внимание:** Этот ключ будет использоваться для покупки звезд на Fragment.\n"
            "Убедитесь, что это безопасно!",
            parse_mode="Markdown",
            reply_markup=keyboard
        )
        
        # Устанавливаем состояние ожидания ключа
        telegram_bot.set_user_state(message.from_user.id, "waiting_ton_key")
        
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

@router.message(F.text == "❌ Отмена")
async def cancel_ton_key(message: Message):
    """Отмена установки TON ключа"""
    try:
        from tgbot.telegrambot import get_telegram_bot
        telegram_bot = get_telegram_bot()
        if telegram_bot:
            telegram_bot.clear_user_state(message.from_user.id)
        
        await message.answer(
            "❌ Настройка TON ключа отменена.",
            reply_markup=ReplyKeyboardRemove()
        )
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

@router.message(F.text)
async def handle_ton_key_input(message: Message):
    """Обработка ввода TON приватного ключа"""
    try:
        from tgbot.telegrambot import get_telegram_bot
        telegram_bot = get_telegram_bot()
        if not telegram_bot:
            return
        
        # Проверяем состояние пользователя
        user_state = telegram_bot.get_user_state(message.from_user.id)
        if user_state != "waiting_ton_key":
            return
        
        # Проверяем формат приватного ключа (базовая валидация)
        ton_key = message.text.strip()
        if len(ton_key) < 64:
            await message.answer(
                "❌ Неверный формат приватного ключа. Ключ должен быть длиннее.\n"
                "Попробуйте еще раз или отправьте '❌ Отмена' для отмены.",
                reply_markup=ReplyKeyboardMarkup(
                    keyboard=[[KeyboardButton(text="❌ Отмена")]],
                    resize_keyboard=True
                )
            )
            return
        
        # Сохраняем ключ в конфиг
        config = load_module_config()
        config["ton_private_key"] = ton_key
        if save_module_config(config):
            telegram_bot.clear_user_state(message.from_user.id)
            await message.answer(
                "✅ TON приватный ключ успешно сохранен!\n\n"
                "Теперь модуль может автоматически покупать звезды на Fragment.",
                parse_mode="Markdown",
                reply_markup=ReplyKeyboardRemove()
            )
        else:
            await message.answer(
                "❌ Ошибка сохранения ключа. Попробуйте еще раз.",
                reply_markup=ReplyKeyboardMarkup(
                    keyboard=[[KeyboardButton(text="❌ Отмена")]],
                    resize_keyboard=True
                )
            )
            
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

@router.message(Command("ton_key_status"))
async def ton_key_status_command(message: Message):
    """Команда для проверки статуса TON ключа"""
    try:
        from tgbot.telegrambot import get_telegram_bot
        telegram_bot = get_telegram_bot()
        if not telegram_bot or message.from_user.id not in telegram_bot.authorized_users:
            await message.answer("❌ У вас нет доступа к этой команде.")
            return
        
        ton_key = get_ton_private_key()
        if ton_key:
            key_preview = ton_key[:8] + "..." + ton_key[-8:]
            status_text = (
                "🔑 **Статус TON ключа:** ✅ НАСТРОЕН\n\n"
                f"**Ключ:** `{key_preview}`\n"
                f"**Модуль:** Готов к покупке звезд\n\n"
                "Используйте /set_ton_key для изменения ключа"
            )
        else:
            status_text = (
                "🔑 **Статус TON ключа:** ❌ НЕ НАСТРОЕН\n\n"
                "Для настройки используйте команду /set_ton_key\n"
                "Или получите инструкцию: /ton_help\n\n"
                "Без TON ключа покупка звезд невозможна!"
            )
        
        await message.answer(status_text, parse_mode="Markdown")
        
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

@router.message(Command("ton_help"))
async def ton_help_command(message: Message):
    """Команда помощи по настройке TON ключа для Артёма"""
    try:
        from tgbot.telegrambot import get_telegram_bot
        telegram_bot = get_telegram_bot()
        if not telegram_bot or message.from_user.id not in telegram_bot.authorized_users:
            await message.answer("❌ У вас нет доступа к этой команде.")
            return
        
        # Создаем инлайн-кнопки
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🔑 Настроить TON ключ", callback_data="setup_ton_key")],
                [InlineKeyboardButton(text="📊 Проверить статус", callback_data="check_ton_status")],
                [InlineKeyboardButton(text="❌ Закрыть справку", callback_data="close_help")]
            ]
        )
        
        help_text = (
            "🆘 **ПОМОЩЬ ДЛЯ АРТЁМА: Настройка TON ключа**\n\n"
            
            "📋 **Что нужно сделать:**\n"
            "1. Установить кошелек TON (рекомендуется **@wallet**)\n"
            "2. Получить приватный ключ от кошелька\n"
            "3. Сохранить ключ в боте\n\n"
            
            "🔧 **Пошаговая инструкция:**\n"
            
            "**1. Установите TON кошелек:**\n"
            "• Скачайте **@wallet** в Telegram\n"
            "• Создайте кошелек и сохраните seed-фразу\n"
            "• Пополните кошелек TON для покупки звезд\n\n"
            
            "**2. Получите приватный ключ:**\n"
            "• В кошельке найдите раздел 'Экспорт ключей'\n"
            "• Скопируйте **Приватный ключ** (Private Key)\n"
            "• Формат: длинная строка из букв и цифр\n\n"
            
            "**3. Сохраните ключ в боте:**\n"
            "• Отправьте команду /set_ton_key\n"
            "• В ответном сообщении вставьте приватный ключ\n"
            "• Бот сохранит ключ и начнет работу\n\n"
            
            "⚠️ **ВАЖНЫЕ ПРЕДУПРЕЖДЕНИЯ:**\n"
            "• Никому не передавайте приватный ключ!\n" 
            "• Храните seed-фразу в безопасном месте\n"
            "• Убедитесь что на кошельке есть TON\n"
            "• Начните с тестовой покупки 1 звезды\n\n"
            
            "💰 **Стоимость звезд:** ~0.1 TON за 1 звезду\n"
            "🔍 **Проверить статус:** /ton_key_status\n"
            "⚙️ **Настроить ключ:** /set_ton_key"
        )
        
        await message.answer(help_text, parse_mode="Markdown", reply_markup=keyboard)
        
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

@router.callback_query(F.data == "setup_ton_key")
async def setup_ton_key_callback(callback_query):
    """Обработка нажатия кнопки настройки TON ключа"""
    try:
        await callback_query.answer()
        await set_ton_key_command(callback_query.message)
    except Exception as e:
        await callback_query.message.answer(f"❌ Ошибка: {str(e)}")

@router.callback_query(F.data == "check_ton_status")
async def check_ton_status_callback(callback_query):
    """Обработка нажатия кнопки проверки статуса"""
    try:
        await callback_query.answer()
        await ton_key_status_command(callback_query.message)
    except Exception as e:
        await callback_query.message.answer(f"❌ Ошибка: {str(e)}")

@router.callback_query(F.data == "close_help")
async def close_help_callback(callback_query):
    """Закрытие справки"""
    try:
        await callback_query.answer("Справка закрыта")
        await callback_query.message.delete()
    except Exception as e:
        await callback_query.message.answer(f"❌ Ошибка: {str(e)}")

def on_module_connected(module):
    from logging import getLogger
    from colorama import Fore
    logger = getLogger("universal.modules")
    logger.info(f"{Fore.GREEN}Модуль {Fore.LIGHTWHITE_EX}{module.meta.name} {Fore.GREEN}подключен")

def on_module_enabled(module):
    from logging import getLogger
    from colorama import Fore
    logger = getLogger("universal.modules")
    logger.info(f"{Fore.GREEN}Модуль {Fore.LIGHTWHITE_EX}{module.meta.name} {Fore.GREEN}включен")

def on_module_disabled(module):
    from logging import getLogger
    from colorama import Fore
    logger = getLogger("universal.modules")
    logger.info(f"{Fore.YELLOW}Модуль {Fore.LIGHTWHITE_EX}{module.meta.name} {Fore.YELLOW}выключен")

# Обработчики событий Playerok
PLAYEROK_EVENT_HANDLERS = {
    EventTypes.NEW_MESSAGE: [on_new_message]
}

# Обработчики событий бота
BOT_EVENT_HANDLERS = {
    "ON_MODULE_CONNECTED": [on_module_connected],
    "ON_MODULE_ENABLED": [on_module_enabled],
    "ON_MODULE_DISABLED": [on_module_disabled]
}

# Роутеры Telegram бота
TELEGRAM_BOT_ROUTERS = [router]
