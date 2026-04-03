import asyncio
import sqlite3
import json
import logging
import random
import datetime
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

with open('config.json', 'r') as f:
    cfg = json.load(f)

bot = Bot(token=cfg['token'])
dp = Dispatcher()

conn = sqlite3.connect('shop.db')
c = conn.cursor()

# Create tables
c.execute('''CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT,
    balance INTEGER DEFAULT 0,
    total_spent INTEGER DEFAULT 0
)''')

c.execute('''CREATE TABLE IF NOT EXISTS skins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    price INTEGER,
    rarity TEXT,
    emoji TEXT
)''')

c.execute('''CREATE TABLE IF NOT EXISTS purchases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    skin_name TEXT,
    key TEXT,
    date TEXT
)''')

# Clear old skins and add new ones
c.execute('DELETE FROM skins')

# Add skins
skins_data = [
    ('Chroma Laser', 25000, 'Godly', '🔮'),
    ('Chroma Heat', 23000, 'Godly', '🔮'),
    ('Laser', 10000, 'Godly', '👑'),
    ('Heat', 9000, 'Godly', '👑'),
    ('Ancient Dragon', 4000, 'Ancient', '🔥'),
    ('Nightblade', 2500, 'Legendary', '✨'),
    ('Amerilaser', 500, 'Classic', '💫'),
    ('Common Skin', 100, 'Common', '🎲')
]

for skin in skins_data:
    c.execute('INSERT OR IGNORE INTO skins (name, price, rarity, emoji) VALUES (?, ?, ?, ?)', skin)
conn.commit()
logger.info(f"✅ Added {len(skins_data)} skins")

# Main menu
def main_menu():
    keyboard = [
        [InlineKeyboardButton(text='💰 Balance', callback_data='balance'),
         InlineKeyboardButton(text='🛒 Shop', callback_data='shop')],
        [InlineKeyboardButton(text='🎰 Roulette', callback_data='roulette'),
         InlineKeyboardButton(text='💳 Deposit', callback_data='deposit')],
        [InlineKeyboardButton(text='📢 Channel', url='https://t.me/dogskins_chanel')]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

@dp.message(Command('start'))
async def start(message):
    user = message.from_user
    c.execute('INSERT OR IGNORE INTO users (id, username) VALUES (?, ?)',
              (user.id, user.username))
    conn.commit()
    await message.answer(f'👋 Welcome {user.first_name}!', reply_markup=main_menu())

@dp.callback_query(lambda c: c.data == 'balance')
async def balance(call):
    user = c.execute('SELECT balance, total_spent FROM users WHERE id = ?', (call.from_user.id,)).fetchone()
    if user:
        await call.answer(f'💰 Balance: {user[0]}\n💸 Spent: {user[1]}', show_alert=True)
    else:
        await call.answer('❌ Error', show_alert=True)

@dp.callback_query(lambda c: c.data == 'shop')
async def shop(call):
    skins = c.execute('SELECT * FROM skins').fetchall()
    if not skins:
        await call.answer('❌ No skins available', show_alert=True)
        return
    
    text = '🛒 **Available skins:**\n\n'
    buttons = []
    for skin in skins:
        text += f'{skin[4]} {skin[1]} - {skin[2]}💰 ({skin[3]})\n'
        buttons.append([InlineKeyboardButton(
            text=f'Buy {skin[1]}',
            callback_data=f'buy_{skin[0]}'
        )])
    buttons.append([InlineKeyboardButton(text='◀️ Back', callback_data='back')])
    
    await call.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons), parse_mode='Markdown')
    await call.answer()

@dp.callback_query(lambda c: c.data.startswith('buy_'))
async def buy(call):
    skin_id = int(call.data.split('_')[1])
    skin = c.execute('SELECT * FROM skins WHERE id = ?', (skin_id,)).fetchone()
    if not skin:
        await call.answer('❌ Skin not found', show_alert=True)
        return
    
    user = c.execute('SELECT balance FROM users WHERE id = ?', (call.from_user.id,)).fetchone()
    if not user:
        await call.answer('❌ User not found', show_alert=True)
        return
    
    if user[0] >= skin[2]:
        key = f'MM2-{skin_id}-{call.from_user.id}-{random.randint(10000,99999)}'
        c.execute('UPDATE users SET balance = balance - ?, total_spent = total_spent + ? WHERE id = ?',
                  (skin[2], skin[2], call.from_user.id))
        c.execute('INSERT INTO purchases (user_id, skin_name, key, date) VALUES (?, ?, ?, ?)',
                  (call.from_user.id, skin[1], key, str(datetime.datetime.now())))
        conn.commit()
        await call.message.answer(f'✅ **Success!**\n\nSkin: {skin[1]}\nKey: `{key}`', parse_mode='Markdown')
    else:
        await call.answer(f'❌ Need {skin[2]}💰', show_alert=True)
    await call.answer()

# ========== ROULETTE ==========
@dp.callback_query(lambda c: c.data == 'roulette')
async def roulette_menu(call):
    user_balance = c.execute('SELECT balance FROM users WHERE id = ?', (call.from_user.id,)).fetchone()
    if not user_balance:
        await call.answer('❌ User not found', show_alert=True)
        return
    
    balance = user_balance[0]
    text = (
        "🎰 **ROULETTE**\n\n"
        f"💰 Your balance: {balance}\n"
        "🎲 Spin cost: 200\n\n"
        "**Chances:**\n"
        "🔮 Godly: 2%\n"
        "👑 Godly: 6%\n"
        "🔥 Ancient: 6%\n"
        "✨ Legendary: 10%\n"
        "💫 Classic: 20%\n"
        "🎲 Common: 56%"
    )
    keyboard = [
        [InlineKeyboardButton(text='🎰 SPIN 200', callback_data='spin')],
        [InlineKeyboardButton(text='◀️ Back', callback_data='back')]
    ]
    await call.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard), parse_mode='Markdown')
    await call.answer()

@dp.callback_query(lambda c: c.data == 'spin')
async def spin(call):
    user_id = call.from_user.id
    spin_cost = 200
    
    user = c.execute('SELECT balance FROM users WHERE id = ?', (user_id,)).fetchone()
    if not user or user[0] < spin_cost:
        await call.answer(f'❌ Need {spin_cost} coins', show_alert=True)
        return
    
    # Get all skins
    all_skins = c.execute('SELECT * FROM skins').fetchall()
    if not all_skins:
        await call.answer('❌ No skins available', show_alert=True)
        return
    
    weights = [1, 1, 3, 3, 6, 10, 20, 56]  # Must match number of skins
    
    # Choose random skin
    chosen = random.choices(all_skins, weights=weights, k=1)[0]
    skin_id, skin_name, skin_price, skin_rarity, skin_emoji = chosen
    
    # Generate key
    key = f'ROULETTE-{skin_id}-{user_id}-{random.randint(10000,99999)}'
    
    # Update database
    c.execute('UPDATE users SET balance = balance - ? WHERE id = ?', (spin_cost, user_id))
    c.execute('UPDATE users SET total_spent = total_spent + ? WHERE id = ?', (skin_price, user_id))
    c.execute('INSERT INTO purchases (user_id, skin_name, key, date) VALUES (?, ?, ?, ?)',
              (user_id, skin_name, key, str(datetime.datetime.now())))
    conn.commit()
    
    # INSTANT RESULT
    result = (
        f"🎰 **YOU WON!**\n\n"
        f"{skin_emoji} **Skin:** {skin_name}\n"
        f"📦 **Rarity:** {skin_rarity}\n"
        f"💰 **Value:** {skin_price}\n"
        f"🔑 **Key:** `{key}`"
    )
    
    await call.message.answer(result, parse_mode='Markdown')
    await call.answer(f'🎉 You won {skin_name}!')

@dp.callback_query(lambda c: c.data == 'deposit')
async def deposit(call):
    text = f'💳 **Send to:**\n`{cfg["wallet"]}`\n\n**Your ID:** `{call.from_user.id}`'
    await call.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text='◀️ Back', callback_data='back')]
    ]), parse_mode='Markdown')
    await call.answer()

@dp.callback_query(lambda c: c.data == 'back')
async def back(call):
    await start(call.message)
    await call.answer()

@dp.message(Command('add'))
async def add(message):
    if message.from_user.id == cfg['admin']:
        try:
            _, uid, amount = message.text.split()
            c.execute('UPDATE users SET balance = balance + ? WHERE id = ?', (int(amount), int(uid)))
            conn.commit()
            await message.answer(f'✅ Added {amount} to user {uid}')
        except:
            await message.answer('❌ Use: /add [user_id] [amount]')

async def main():
    logger.info('🚀 Bot started!')
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())