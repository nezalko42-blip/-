<meta name='viewport' content='width=device-width, initial-scale=1'/>import logging
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import math
import asyncio
from datetime import datetime, timedelta

# ===== ТОКЕН (ВАШ) =====
TOKEN = "8724862726:AAG6frfdF085HAJzEfltN0Uqor0WLAwEcwU"

# ===== ВКЛЮЧАЕМ ЛОГИ =====
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# ===== ХРАНИЛИЩЕ =====
# active_users: user_id -> {"lat": float, "lon": float, "expires": datetime}
active_users = {}

# ===== ФУНКЦИЯ РАСЧЁТА РАССТОЯНИЯ =====
def haversine(lat1, lon1, lat2, lon2):
    R = 6371000  # Радиус Земли в метрах
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = math.sin(delta_phi/2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

# ===== КОМАНДА /START =====
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    keyboard = [
        [KeyboardButton("📍 Включить поиск", request_location=True)],
        ["❌ Выключить поиск"],
        ["ℹ️ Помощь"]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    await update.message.reply_text(
        f"Привет, {user.first_name}!\n\n"
        "Я -- бот «Рядом».\n"
        "Нажми «📍 Включить поиск» и отправь геолокацию, чтобы найти тех, кто рядом.\n"
        "Если кто-то окажется в радиусе 100 метров -- я подам сигнал!",
        reply_markup=reply_markup
    )

# ===== ОБРАБОТКА ГЕОЛОКАЦИИ =====
async def handle_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    location = update.message.location
    lat = location.latitude
    lon = location.longitude
    
    # Сохраняем пользователя на 1 час
    expires = datetime.now() + timedelta(hours=1)
    active_users[user_id] = {"lat": lat, "lon": lon, "expires": expires}
    
    await update.message.reply_text(
        f"✅ Вы в поиске до {expires.strftime('%H:%M')}.\n"
        "Я буду следить за теми, кто рядом. Удачи!"
    )
    
    # Проверяем совпадения
    await check_matches(context, user_id, lat, lon)

# ===== ПРОВЕРКА СОВПАДЕНИЙ =====
async def check_matches(context: ContextTypes.DEFAULT_TYPE, user_id: int, lat: float, lon: float):
    for other_id, data in active_users.items():
        if other_id == user_id:
            continue
        if data["expires"] < datetime.now():
            continue
        distance = haversine(lat, lon, data["lat"], data["lon"])
        if distance <= 100:  # 100 метров
            # Отправляем сигнал обоим
            await context.bot.send_message(
                chat_id=user_id,
                text="🔔 ВНИМАНИЕ! Рядом с вами находится человек, который тоже ищет знакомства!\nПросто скажите «Привет» -- это ваш момент!"
            )
            await context.bot.send_message(
                chat_id=other_id,
                text="🔔 ВНИМАНИЕ! Рядом с вами находится человек, который тоже ищет знакомства!\nПросто скажите «Привет» -- это ваш момент!"
            )

# ===== ВЫКЛЮЧЕНИЕ ПОИСКА =====
async def off(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in active_users:
        del active_users[user_id]
    await update.message.reply_text("❌ Поиск выключен. Вы больше не видны другим.")

# ===== ПОМОЩЬ =====
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🔍 Как это работает:\n"
        "1. Нажми «📍 Включить поиск» и отправь геолокацию.\n"
        "2. Бот будет искать других в радиусе 100 метров.\n"
        "3. Если кто-то рядом -- оба получите сигнал!\n\n"
        "Никаких имён и фото -- только вы и момент."
    )

# ===== ОБРАБОТЧИК ТЕКСТА (КНОПКИ) =====
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    if text == "❌ Выключить поиск":
        await off(update, context)
    elif text == "ℹ️ Помощь":
        await help_command(update, context)
    else:
        await update.message.reply_text("Используй кнопки меню.")

# ===== ОЧИСТКА ПРОСРОЧЕННЫХ =====
async def clean_expired():
    while True:
        now = datetime.now()
        expired = [uid for uid, data in active_users.items() if data["expires"] < now]
        for uid in expired:
            del active_users[uid]
        await asyncio.sleep(60)  # Проверка раз в минуту

# ===== ЗАПУСК =====
def main():
    app = Application.builder().token(TOKEN).build()
    
    # Команды
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("near", start))  # /near как альтернатива
    
    # Геолокация
    app.add_handler(MessageHandler(filters.LOCATION, handle_location))
    
    # Текст (кнопки)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    
    # Запускаем фоновую очистку
    loop = asyncio.get_event_loop()
    loop.create_task(clean_expired())
    
    print("✅ Бот запущен и готов к работе!")
    app.run_polling()

if __name__ == "__main__":
    main()