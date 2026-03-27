import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
import json
import os
from datetime import datetime
import re
import requests
import threading
import time

# Bot Token ကို @BotFather ကနေရယူပါ
BOT_TOKEN = "8424164745:AAFnJKLrQpvqnqCC4DtBmQCoNBfF6U7rmAA"

# ntfy Configuration
NTFY_TOPIC = "reseller_bot_notifications"  # သင့်စိတ်ကြိုက်ပြောင်းနိုင်ပါသည်
NTFY_SERVER = "https://ntfy.sh"  # Default ntfy server

# Logging သတ်မှတ်ခြင်း
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Admin User ID ထည့်ရန် (သင့်ရဲ့ Telegram User ID)
ADMIN_USER_ID = 7871625470

# ဖိုင်အမည်များ သတ်မှတ်ခြင်း
BALANCE_FILE = "user_balances.json"
PENDING_ACCOUNTS_FILE = "pending_accounts.json"
PENDING_TOPUPS_FILE = "pending_topups.json"
FREE_ACCOUNTS_FILE = "free_accounts.json"
PAID_ACCOUNTS_FILE = "paid_accounts.json"
HIDDIFY_KEYS_FILE = "hiddify_keys.json"
HIDDIFY_ORDERS_FILE = "hiddify_orders.json"

# Express VPN ဈေးနှုန်းများ
VPN_PRICES = {
    "1_month": {"name": "1 Month", "price": 3000, "duration": "1 လ", "callback": "vpn_1month", "plan_key": "1_month"},
    "1_year": {"name": "1 Year", "price": 10000, "duration": "1 နှစ်", "callback": "vpn_1year", "plan_key": "1_year"},
    "2_years": {"name": "2 Years", "price": 16000, "duration": "2 နှစ်", "callback": "vpn_2years", "plan_key": "2_years"}
}

# Hiddify ဈေးနှုန်းများ
HIDDIFY_PRICES = {
    "50gb": {"name": "50 GB", "price": 4000, "callback": "hiddify_50gb"},
    "100gb": {"name": "100 GB", "price": 7000, "callback": "hiddify_100gb"},
    "150gb": {"name": "150 GB", "price": 12000, "callback": "hiddify_150gb"}
}

# Hiddify Server များ
HIDDIFY_SERVERS = {
    "japan": {"name": "Japan 🎌", "emoji": "🎌", "callback": "server_japan"},
    "singapore": {"name": "Singapore 🇸🇬", "emoji": "🇸🇬", "callback": "server_singapore"},
    "usa": {"name": "United States 🇺🇲", "emoji": "🇺🇲", "callback": "server_usa"}
}

# ==================== ntfy Notification Function ====================

def send_ntfy_notification(title, message, priority=3):
    """
    ntfy server သို့ notification ပို့ရန်
    priority: 1=min, 2=low, 3=default, 4=high, 5=max
    """
    try:
        # ntfy server သို့ POST request ပို့မယ်
        url = f"{NTFY_SERVER}/{NTFY_TOPIC}"
        
        headers = {
            "Title": title,
            "Priority": str(priority),
            "Tags": "warning,telegram"
        }
        
        response = requests.post(
            url,
            data=message.encode('utf-8'),
            headers=headers,
            timeout=5
        )
        
        if response.status_code == 200:
            logger.info(f"ntfy notification sent successfully: {title}")
            return True
        else:
            logger.error(f"ntfy notification failed: {response.status_code}")
            return False
            
    except Exception as e:
        logger.error(f"ntfy notification error: {e}")
        return False

def send_ntfy_async(title, message, priority=3):
    """Async ဖြင့် ntfy notification ပို့ရန် (blocking မဖြစ်စေရန်)"""
    def send():
        send_ntfy_notification(title, message, priority)
    
    thread = threading.Thread(target=send)
    thread.daemon = True
    thread.start()

# ==================== Data Load/Save Functions ====================

def load_balances():
    """ငွေလက်ကျန်များကို Load လုပ်ခြင်း"""
    if os.path.exists(BALANCE_FILE):
        with open(BALANCE_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_balances(balances):
    """ငွေလက်ကျန်များကို သိမ်းဆည်းခြင်း"""
    with open(BALANCE_FILE, 'w', encoding='utf-8') as f:
        json.dump(balances, f, indent=4, ensure_ascii=False)

def load_pending_accounts():
    """စောင့်ဆိုင်းနေသော အကောင့်များ Load လုပ်ခြင်း"""
    if os.path.exists(PENDING_ACCOUNTS_FILE):
        with open(PENDING_ACCOUNTS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_pending_accounts(accounts):
    """စောင့်ဆိုင်းနေသော အကောင့်များ သိမ်းဆည်းခြင်း"""
    with open(PENDING_ACCOUNTS_FILE, 'w', encoding='utf-8') as f:
        json.dump(accounts, f, indent=4, ensure_ascii=False)

def load_pending_topups():
    """စောင့်ဆိုင်းနေသော ငွေဖြည့်မှုများ Load လုပ်ခြင်း"""
    if os.path.exists(PENDING_TOPUPS_FILE):
        with open(PENDING_TOPUPS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_pending_topups(topups):
    """စောင့်ဆိုင်းနေသော ငွေဖြည့်မှုများ သိမ်းဆည်းခြင်း"""
    with open(PENDING_TOPUPS_FILE, 'w', encoding='utf-8') as f:
        json.dump(topups, f, indent=4, ensure_ascii=False)

def load_free_accounts():
    """Free VPN အကောင့်များ Load လုပ်ခြင်း"""
    if os.path.exists(FREE_ACCOUNTS_FILE):
        with open(FREE_ACCOUNTS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"1year": []}  # 1 Year အကောင့်များအတွက်

def save_free_accounts(accounts):
    """Free VPN အကောင့်များ သိမ်းဆည်းခြင်း"""
    with open(FREE_ACCOUNTS_FILE, 'w', encoding='utf-8') as f:
        json.dump(accounts, f, indent=4, ensure_ascii=False)

def load_paid_accounts():
    """Paid VPN အကောင့်များ Load လုပ်ခြင်း"""
    if os.path.exists(PAID_ACCOUNTS_FILE):
        with open(PAID_ACCOUNTS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {
        "1_month": [],  # 1 Month အကောင့်များ
        "1_year": [],   # 1 Year အကောင့်များ
        "2_years": []   # 2 Years အကောင့်များ
    }

def save_paid_accounts(accounts):
    """Paid VPN အကောင့်များ သိမ်းဆည်းခြင်း"""
    with open(PAID_ACCOUNTS_FILE, 'w', encoding='utf-8') as f:
        json.dump(accounts, f, indent=4, ensure_ascii=False)

def load_hiddify_keys():
    """Hiddify Keys များ Load လုပ်ခြင်း"""
    if os.path.exists(HIDDIFY_KEYS_FILE):
        with open(HIDDIFY_KEYS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {
        "50gb": {"japan": [], "singapore": [], "usa": []},
        "100gb": {"japan": [], "singapore": [], "usa": []},
        "150gb": {"japan": [], "singapore": [], "usa": []}
    }

def save_hiddify_keys(keys):
    """Hiddify Keys များ သိမ်းဆည်းခြင်း"""
    with open(HIDDIFY_KEYS_FILE, 'w', encoding='utf-8') as f:
        json.dump(keys, f, indent=4, ensure_ascii=False)

def load_hiddify_orders():
    """Hiddify မှာယူမှုများ Load လုပ်ခြင်း"""
    if os.path.exists(HIDDIFY_ORDERS_FILE):
        with open(HIDDIFY_ORDERS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_hiddify_orders(orders):
    """Hiddify မှာယူမှုများ သိမ်းဆည်းခြင်း"""
    with open(HIDDIFY_ORDERS_FILE, 'w', encoding='utf-8') as f:
        json.dump(orders, f, indent=4, ensure_ascii=False)

# Data Dictionary များ Initialize လုပ်ခြင်း
user_balances = load_balances()
pending_accounts = load_pending_accounts()
pending_topups = load_pending_topups()
free_accounts = load_free_accounts()
paid_accounts = load_paid_accounts()
hiddify_keys = load_hiddify_keys()
hiddify_orders = load_hiddify_orders()

# ==================== Broadcast / Announcement Functions ====================

async def admin_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် သတိပေးချက်စာ (Broadcast) ပို့ရန် Command - User အားလုံးကို ပို့မည်"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။ Admin မှသာအသုံးပြုနိုင်သည်။")
        return
    
    # စာသားကို ဖော်ပြမယ်
    if not context.args and not update.message.reply_to_message:
        await update.message.reply_text(
            "⚠️ **သတိပေးချက်စာ ပို့ရန် ပုံစံများ**\n\n"
            "**၁။ တိုက်ရိုက်ရေးသားပို့ရန်:**\n"
            "`/broadcast သတိပေးချက်စာ`\n\n"
            "**၂။ ပြန်ကြားစာအုပ်စာဖြင့်ပို့ရန်:**\n"
            "- အရင် စာတစ်စောင်ကို Reply လုပ်ပါ\n"
            "- ပြီးရင် /broadcast လို့ရိုက်ပါ\n\n"
            "**ဥပမာ:**\n"
            "`/broadcast မနက်ဖြန် Express VPN စျေးနှုန်းများ ပြောင်းလဲမည်။`",
            parse_mode='Markdown'
        )
        return
    
    # စာသားရယူခြင်း
    if update.message.reply_to_message:
        # Reply လုပ်ထားတဲ့ စာကိုယူမယ်
        broadcast_text = update.message.reply_to_message.text or update.message.reply_to_message.caption
        if not broadcast_text:
            await update.message.reply_text("❌ Reply လုပ်ထားတဲ့စာမှာ စာသားမပါပါ။")
            return
    else:
        # တိုက်ရိုက်ရေးထားတဲ့ စာသားကိုယူမယ်
        broadcast_text = ' '.join(context.args)
    
    if not broadcast_text:
        await update.message.reply_text("❌ စာသားရိုက်ထည့်ပေးပါ။")
        return
    
    # အတည်ပြုခလုပ်
    keyboard = [
        [InlineKeyboardButton("✅ ပို့မည်", callback_data='confirm_broadcast')],
        [InlineKeyboardButton("❌ မပို့တော့ပါ", callback_data='cancel_broadcast')],
        [InlineKeyboardButton("🔍 စမ်းကြည့်ရန် (Test)", callback_data='test_broadcast')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # User အားလုံးကိုရှာမယ်
    all_user_ids = []
    for key in user_balances.keys():
        if not key.endswith('_updated'):  # ငွေလက်ကျန်ရှိသူများ
            all_user_ids.append(key)
    
    # Admin ကိုလည်း ထည့်မယ် (လက်ကျန်မရှိရင်တောင်)
    if str(ADMIN_USER_ID) not in all_user_ids:
        all_user_ids.append(str(ADMIN_USER_ID))
    
    total_users = len(all_user_ids)
    
    # Admin ကိုပြမယ်
    await update.message.reply_text(
        f"📢 **သတိပေးချက်စာ အတည်ပြုခြင်း**\n\n"
        f"**အောက်ပါစာကို User အားလုံးဆီပို့ရန်:**\n\n"
        f"---\n"
        f"{broadcast_text}\n"
        f"---\n\n"
        f"စုစုပေါင်း User ဦးရေ: **{total_users}** ယောက်\n\n"
        f"ဆက်လက်ဆောင်ရွက်ရန် ရွေးချယ်ပါ။",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    
    # Broadcast စာသားကို temporary သိမ်းမယ်
    context.user_data['broadcast_text'] = broadcast_text
    context.user_data['total_users'] = total_users

async def handle_broadcast_confirmation(update: Update, context: ContextTypes.DEFAULT_TYPE, is_test=False):
    """Broadcast အတည်ပြုချက်ကို ကိုင်တွယ်ရန်"""
    query = update.callback_query
    user = query.from_user
    
    if user.id != ADMIN_USER_ID:
        await query.answer("⛔ ခွင့်မပြုပါ။", show_alert=True)
        return
    
    if 'broadcast_text' not in context.user_data:
        await query.edit_message_text("❌ ယခင်စာသား ပျောက်ဆုံးနေပါသည်။ ထပ်မံကြိုးစားပါ။")
        return
    
    broadcast_text = context.user_data['broadcast_text']
    
    if is_test:
        # Test mode - Admin ကိုပဲပို့မယ်
        await query.edit_message_text("📤 **Test ပို့နေပါသည်...**")
        
        try:
            await context.bot.send_message(
                chat_id=ADMIN_USER_ID,
                text=f"🔔 **TEST MESSAGE**\n\n{broadcast_text}"
            )
            await query.edit_message_text(
                "✅ Test အောင်မြင်ပါသည်။\n"
                "အကယ်၍ ပို့လိုပါက 'ပို့မည်' ခလုပ်ကို ထပ်နှိပ်ပါ။"
            )
        except Exception as e:
            await query.edit_message_text(f"❌ Test မအောင်မြင်ပါ။\nError: {str(e)}")
        
        return
    
    # Actual broadcast
    await query.edit_message_text("📢 **သတိပေးချက်စာများ ပို့နေပါသည်...**\n\nကျေးဇူးပြု၍ ခဏစောင့်ပါ။")
    
    success_count = 0
    fail_count = 0
    failed_users = []
    
    # User အားလုံးကိုယူမယ်
    all_user_ids = []
    for key in user_balances.keys():
        if not key.endswith('_updated'):  # ငွေလက်ကျန်ရှိသူများ
            all_user_ids.append(key)
    
    # Admin ကိုလည်း ထည့်မယ် (လက်ကျန်မရှိရင်တောင်)
    if str(ADMIN_USER_ID) not in all_user_ids:
        all_user_ids.append(str(ADMIN_USER_ID))
    
    total_users = len(all_user_ids)
    
    # တစ်ယောက်ချင်းစီပို့မယ်
    for user_id in all_user_ids:
        try:
            await context.bot.send_message(
                chat_id=int(user_id),
                text=f"📢 **သတိပေးချက်**\n\n{broadcast_text}",
                parse_mode='Markdown'
            )
            success_count += 1
        except Exception as e:
            fail_count += 1
            failed_users.append(user_id)
            logger.error(f"Broadcast failed for user {user_id}: {e}")
    
    # ရလဒ်ပြမယ်
    result_message = f"""📊 **သတိပေးချက်စာ ပို့ခြင်း ရလဒ်**

✅ အောင်မြင်သူ: {success_count} ယောက်
❌ မအောင်မြင်သူ: {fail_count} ယောက်
👥 စုစုပေါင်း: {total_users} ယောက်
"""
    
    if failed_users:
        result_message += f"\n❌ **မအောင်မြင်သော User များ:**\n"
        for uid in failed_users[:5]:  # ၅ ယောက်ပဲပြမယ်
            result_message += f"• `{uid}`\n"
        if len(failed_users) > 5:
            result_message += f"...နှင့် {len(failed_users) - 5} ယောက်\n"
    
    keyboard = [[InlineKeyboardButton("📌 Main Menu", callback_data='main_menu_admin')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        text=result_message,
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    
    # Clean up
    del context.user_data['broadcast_text']
    if 'total_users' in context.user_data:
        del context.user_data['total_users']

async def admin_broadcast_to_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် သီးသန့် User တစ်ယောက်ကို သတိပေးချက်စာ ပို့ရန်"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။")
        return
    
    args = context.args
    if len(args) < 2:
        await update.message.reply_text(
            "⚠️ ပုံစံမှားယွင်းနေပါသည်။\n"
            "အသုံးပြုပုံ: `/msg [user_id] [စာသား]`\n"
            "ဥပမာ: `/msg 6931544887 မင်္ဂလာပါ သင်၏အကောင့်သက်တမ်းကုန်ခါနီးပါပြီ။`",
            parse_mode='Markdown'
        )
        return
    
    target_user_id = args[0]
    message_text = ' '.join(args[1:])
    
    try:
        # User ရှိမရှိစစ်ဆေးမယ်
        await context.bot.send_chat_action(chat_id=int(target_user_id), action="typing")
        
        # စာပို့မယ်
        await context.bot.send_message(
            chat_id=int(target_user_id),
            text=f"📝 **Admin ထံမှ စာ**\n\n{message_text}",
            parse_mode='Markdown'
        )
        
        await update.message.reply_text(
            f"✅ User ID `{target_user_id}` ဆီသို့ စာအောင်မြင်စွာပို့ပြီးပါပြီ။",
            parse_mode='Markdown'
        )
        
    except Exception as e:
        await update.message.reply_text(
            f"❌ User ID `{target_user_id}` ဆီသို့ စာမပို့နိုင်ပါ။\n"
            f"အကြောင်းအရင်း: {str(e)}",
            parse_mode='Markdown'
        )

# ==================== Menu Display Functions ====================

async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, user_first_name=None):
    """Main Menu ပြသရန် - Updated with new buttons"""
    if user_first_name is None:
        if update.callback_query:
            user = update.callback_query.from_user
        else:
            user = update.effective_user
        user_first_name = user.first_name
    
    welcome_message = f"""မင်္ဂလာပါ {user_first_name}!
    
ကျွန်ုပ်တို့ရဲ့ Bot ဆီကြိုဆိုပါတယ်။

အောက်ပါ ခလုပ်တွေကိုသုံးပြီး လုပ်ဆောင်နိုင်ပါတယ်။"""

    keyboard = [
        [InlineKeyboardButton("🔒 Express VPN ဈေးကြည့်ရန်", callback_data='vpn_prices')],
        [InlineKeyboardButton("🎁 Express VPN Free ရယူမည်", callback_data='free_vpn_menu')],
        [InlineKeyboardButton("🔑 Hiddify Key ဝယ်ရန်", callback_data='hiddify_menu')],
        [InlineKeyboardButton("💰 ငွေဖြည့်ရန်", callback_data='top_up')],
        [InlineKeyboardButton("📤 ငွေလွှဲပြေစာပို့ရန်", callback_data='send_receipt')],
        [InlineKeyboardButton("💳 ငွေလက်ကျန်စစ်ဆေးရန်", callback_data='check_balance')],
        [InlineKeyboardButton("⚠️ Express VPN Error တင်ပြရန်", callback_data='report_error')],
        [InlineKeyboardButton("📖 ငွေဖြည့်နည်း/အကောင့်ဝယ်နည်း", callback_data='how_to_buy')],
        [InlineKeyboardButton("📞 Contact Admin", callback_data='contact_admin')]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.edit_message_text(welcome_message, reply_markup=reply_markup)
    else:
        await update.message.reply_text(welcome_message, reply_markup=reply_markup)

async def show_free_vpn_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Free VPN Menu ပြသရန်"""
    query = update.callback_query
    
    # ရရှိနိုင်သော အကောင့်အရေအတွက်
    available_count = len([acc for acc in free_accounts["1year"] if acc["status"] == "available"])
    
    free_vpn_message = f"""🎁 **Express VPN Free ရယူမည်**

အောက်ပါ Free VPN များကို ရွေးချယ်နိုင်ပါသည်။

📌 **ရရှိနိုင်သော Free VPN များ:**
• 1 Year VPN Account (အခမဲ့) - လက်ရှိ {available_count} ခုရရှိနိုင်

✨ **သတိပြုရန်:**
• တစ်ရက်လျှင် တစ်ကြိမ်သာ ရယူနိုင်ပါသည်။
• အကောင့်များ ပြတ်လပ်ပါက စောင့်ဆိုင်းရနိုင်ပါသည်။

ရွေးချယ်လိုသော Plan ကိုနှိပ်ပါ။"""
    
    keyboard = [
        [InlineKeyboardButton("📆 1 Year VPN Account (အခမဲ့)", callback_data='request_free_1year')],
        [InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        text=free_vpn_message,
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

async def show_hiddify_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Hiddify Menu ပြသရန်"""
    query = update.callback_query
    
    hiddify_message = """🔑 **Hiddify Key ဝယ်ယူရန်**

**ရရှိနိုင်သော Server များ:**
• Japan 🎌
• Singapore 🇸🇬
• United States 🇺🇲

💰 **ဈေးနှုန်းများ:**
• 50 GB - 4000 Ks
• 100 GB - 7000 Ks
• 150 GB - 12000 Ks

သင်ဝယ်ယူလိုသော Plan ကို ရွေးချယ်ပါ။"""
    
    keyboard = [
        [InlineKeyboardButton("🇯🇵 Japan - 50 GB (4000 Ks)", callback_data='hiddify_select_50gb_japan')],
        [InlineKeyboardButton("🇯🇵 Japan - 100 GB (7000 Ks)", callback_data='hiddify_select_100gb_japan')],
        [InlineKeyboardButton("🇯🇵 Japan - 150 GB (12000 Ks)", callback_data='hiddify_select_150gb_japan')],
        [InlineKeyboardButton("🇸🇬 Singapore - 50 GB (4000 Ks)", callback_data='hiddify_select_50gb_singapore')],
        [InlineKeyboardButton("🇸🇬 Singapore - 100 GB (7000 Ks)", callback_data='hiddify_select_100gb_singapore')],
        [InlineKeyboardButton("🇸🇬 Singapore - 150 GB (12000 Ks)", callback_data='hiddify_select_150gb_singapore')],
        [InlineKeyboardButton("🇺🇲 USA - 50 GB (4000 Ks)", callback_data='hiddify_select_50gb_usa')],
        [InlineKeyboardButton("🇺🇲 USA - 100 GB (7000 Ks)", callback_data='hiddify_select_100gb_usa')],
        [InlineKeyboardButton("🇺🇲 USA - 150 GB (12000 Ks)", callback_data='hiddify_select_150gb_usa')],
        [InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        text=hiddify_message,
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

async def show_vpn_prices(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Express VPN ဈေးနှုန်းများပြသရန်"""
    query = update.callback_query
    
    vpn_message = """🔒 **Express VPN ဈေးနှုန်းများ**

အောက်ပါ Plan များကို ရွေးချယ်နိုင်ပါသည်။

💰 **ဈေးနှုန်းများ:**
• 1 Month - 3500 Ks
• 1 Year - 11000 Ks (လ 916.67 Ks သာကျသင့်)
• 2 Years - 20000 Ks (လ 833.33 Ks သာကျသင့်)

✨ **ဝန်ဆောင်မှုများ:**
• မြန်ဆန်သော Connection
• ကမ္ဘာတဝှမ်း Server ပေါင်း 3000+
• 24/7 Customer Support
• No Log Policy

ရွေးချယ်လိုသော Plan ကိုနှိပ်ပါ။"""
    
    keyboard = [
        [
            InlineKeyboardButton("📅 1 Month - 3500 Ks", callback_data='vpn_1month'),
            InlineKeyboardButton("📆 1 Year - 11000 Ks", callback_data='vpn_1year')
        ],
        [InlineKeyboardButton("🗓 2 Years - 20000 Ks", callback_data='vpn_2years')],
        [InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        text=vpn_message,
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

# ==================== New Button Handlers ====================

async def handle_report_error(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Express VPN Error တင်ပြရန် - Admin ထံသို့ တိုက်ရိုက်ခေါ်ဆောင်သွားမည်"""
    query = update.callback_query
    
    keyboard = [
        [InlineKeyboardButton("👤 Admin ကိုဆက်သွယ်ရန်", url="https://t.me/minkhant8792")],
        [InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        text="⚠️ **Express VPN Error တင်ပြရန်**\n\n"
        "အောက်ပါ Admin လင့်ခ်ကိုနှိပ်ပြီး သင်၏ Error အကြောင်းအရာကို အသေးစိတ်ပို့ပေးပါ။\n\n"
        "📌 **ပါဝင်သင့်သောအချက်များ:**\n"
        "• Error ဖြစ်ပေါ်သည့် အချိန်\n"
        "• သုံးနေသော Plan\n"
        "• Error Message ပုံ\n\n"
        "Admin မှ အမြန်ဆုံးဖြေရှင်းပေးပါမည်။",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

async def handle_how_to_buy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ငွေဖြည့်နည်းနှင့်အကောင့်ဝယ်နည်းကြည့်ရန်"""
    query = update.callback_query
    
    keyboard = [
        [InlineKeyboardButton("📖 ငွေဖြည့်နည်း/အကောင့်ဝယ်နည်း", url="https://t.me/niko_digital/48")],
        [InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        text="📖 **ငွေဖြည့်နည်းနှင့်အကောင့်ဝယ်နည်း**\n\n"
        "အောက်ပါလင့်ခ်ကိုနှိပ်ပြီး အသေးစိတ် လေ့လာနိုင်ပါသည်။\n\n"
        "အဆင့်ဆင့်ဖော်ပြထားပါသည်။\n"
        "လိုအပ်ပါက Admin ကိုလည်း ဆက်သွယ်မေးမြန်းနိုင်ပါသည်။",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

# ==================== Free VPN Auto Response Functions ====================

async def admin_add_free_account(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် Free VPN အကောင့်ထည့်ရန် Command"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။ Admin မှသာအသုံးပြုနိုင်သည်။")
        return
    
    args = context.args
    if len(args) < 1:
        await update.message.reply_text(
            "⚠️ ပုံစံမှားယွင်းနေပါသည်။\n"
            "အသုံးပြုပုံ: /addfree [အကောင့်အချက်အလက်များ]\n"
            "ဥပမာ: /addfree Username: freevpn1 | Password: pass123 | Expiry: 2026-12-31"
        )
        return
    
    account_info = ' '.join(args)
    
    # အကောင့်အသစ်ကို ထည့်မယ်
    free_accounts["1year"].append({
        "info": account_info,
        "added_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": "available"  # available, used
    })
    save_free_accounts(free_accounts)
    
    available_count = len([acc for acc in free_accounts['1year'] if acc['status'] == 'available'])
    
    await update.message.reply_text(
        f"✅ Free VPN အကောင့်အသစ် ထည့်သွင်းပြီးပါပြီ။\n"
        f"📊 လက်ရှိရရှိနိုင်သော အကောင့်ပေါင်း: {available_count}"
    )

async def admin_list_free_accounts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် Free VPN အကောင့်စာရင်းကြည့်ရန်"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။")
        return
    
    available_accounts = [acc for acc in free_accounts["1year"] if acc["status"] == "available"]
    used_accounts = [acc for acc in free_accounts["1year"] if acc["status"] == "used"]
    
    message = f"""📋 **Free VPN အကောင့်များ**

✅ ရရှိနိုင်သော အကောင့်: {len(available_accounts)}
❌ သုံးပြီးသား အကောင့်: {len(used_accounts)}
📊 စုစုပေါင်း အကောင့်: {len(free_accounts['1year'])}

"""
    
    if available_accounts:
        message += "\n**ရရှိနိုင်သော အကောင့်များ:**\n"
        for i, acc in enumerate(available_accounts[:5], 1):
            message += f"{i}. {acc['info']} (စိုက်ထည့်ရက်: {acc['added_date']})\n"
    
    if len(available_accounts) > 5:
        message += f"...နှင့် {len(available_accounts) - 5} ခုထပ်ရှိ\n"
    
    keyboard = [
        [InlineKeyboardButton("📌 Main Menu", callback_data='main_menu_admin')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(message, parse_mode='Markdown', reply_markup=reply_markup)

async def admin_delete_free_account(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် Free VPN အကောင့်ဖျက်ရန် Command"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။ Admin မှသာအသုံးပြုနိုင်သည်။")
        return
    
    args = context.args
    if len(args) < 1:
        # အကောင့်စာရင်းပြမယ်
        available_accounts = [acc for acc in free_accounts["1year"] if acc["status"] == "available"]
        
        if not available_accounts:
            await update.message.reply_text("📭 ဖျက်ရန် အကောင့်မရှိပါ။")
            return
        
        message = "📋 **ဖျက်ရန် ရွေးချယ်နိုင်သော အကောင့်များ**\n\n"
        message += "**အကောင့်ဖျက်ရန် အသုံးပြုပုံ:**\n"
        message += "/delfree [အကောင့်နံပါတ်]\n\n"
        message += "**ဥပမာ:** /delfree 1\n\n"
        message += "**ရရှိနိုင်သော အကောင့်များ:**\n"
        
        for i, acc in enumerate(available_accounts, 1):
            message += f"{i}. {acc['info']}\n"
        
        await update.message.reply_text(message, parse_mode='Markdown')
        return
    
    try:
        account_number = int(args[0])
        
        # ရရှိနိုင်သော အကောင့်များစာရင်း
        available_accounts = [acc for acc in free_accounts["1year"] if acc["status"] == "available"]
        
        if not available_accounts:
            await update.message.reply_text("📭 ဖျက်ရန် အကောင့်မရှိပါ။")
            return
        
        if account_number < 1 or account_number > len(available_accounts):
            await update.message.reply_text(f"❌ အကောင့်နံပါတ် {account_number} မှားယွင်းနေပါသည်။")
            return
        
        # ဖျက်ရမည့် အကောင့်
        account_to_delete = available_accounts[account_number - 1]
        account_info = account_to_delete["info"]
        
        # အကောင့်ကို list ထဲမှ ဖယ်ရှားမယ်
        for i, acc in enumerate(free_accounts["1year"]):
            if acc["info"] == account_info:
                free_accounts["1year"].pop(i)
                break
        
        save_free_accounts(free_accounts)
        
        remaining_count = len([acc for acc in free_accounts["1year"] if acc["status"] == "available"])
        
        await update.message.reply_text(
            f"✅ အကောင့်ကို ဖျက်ပြီးပါပြီ။\n\n"
            f"📋 **ဖျက်လိုက်သော အကောင့်:**\n`{account_info}`\n\n"
            f"📊 ကျန်ရှိ အကောင့်ပေါင်း: {remaining_count}"
        )
        
    except ValueError:
        await update.message.reply_text("❌ အကောင့်နံပါတ်သည် ဂဏန်းသာဖြစ်ရပါမည်။")

# ==================== Paid VPN Admin Functions ====================

async def admin_add_paid_account(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် Paid VPN အကောင့်ထည့်ရန် Command"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။ Admin မှသာအသုံးပြုနိုင်သည်။")
        return
    
    args = context.args
    if len(args) < 2:
        await update.message.reply_text(
            "⚠️ ပုံစံမှားယွင်းနေပါသည်။\n"
            "အသုံးပြုပုံ: /addpaid [plan] [အကောင့်အချက်အလက်များ]\n"
            "plan ရွေးချယ်စရာများ: 1_month, 1_year, 2_years\n"
            "ဥပမာ: /addpaid 1_month Username: vpn123 | Password: pass123 | Expiry: 2026-12-31"
        )
        return
    
    plan = args[0].lower()
    account_info = ' '.join(args[1:])
    
    if plan not in ["1_month", "1_year", "2_years"]:
        await update.message.reply_text("❌ Plan မှားယွင်းနေပါသည်။ 1_month, 1_year, 2_years သာရွေးချယ်ပါ။")
        return
    
    # အကောင့်အသစ်ကို ထည့်မယ်
    paid_accounts[plan].append({
        "info": account_info,
        "added_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": "available"  # available, used
    })
    save_paid_accounts(paid_accounts)
    
    plan_names = {"1_month": "1 Month", "1_year": "1 Year", "2_years": "2 Years"}
    available_count = len([acc for acc in paid_accounts[plan] if acc['status'] == 'available'])
    
    await update.message.reply_text(
        f"✅ {plan_names[plan]} VPN အကောင့်အသစ် ထည့်သွင်းပြီးပါပြီ။\n"
        f"📊 လက်ရှိရရှိနိုင်သော အကောင့်ပေါင်း: {available_count}"
    )

async def admin_list_paid_accounts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် Paid VPN အကောင့်စာရင်းကြည့်ရန်"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။")
        return
    
    plan_names = {"1_month": "1 Month", "1_year": "1 Year", "2_years": "2 Years"}
    message = "📋 **Paid VPN အကောင့်များ**\n\n"
    
    for plan_key, plan_name in plan_names.items():
        available_accounts = [acc for acc in paid_accounts[plan_key] if acc["status"] == "available"]
        used_accounts = [acc for acc in paid_accounts[plan_key] if acc["status"] == "used"]
        
        message += f"**{plan_name}**\n"
        message += f"✅ ရရှိနိုင်သော အကောင့်: {len(available_accounts)}\n"
        message += f"❌ သုံးပြီးသား အကောင့်: {len(used_accounts)}\n"
        message += f"📊 စုစုပေါင်း: {len(paid_accounts[plan_key])}\n\n"
        
        if available_accounts:
            message += "**ရရှိနိုင်သော အကောင့်များ:**\n"
            for i, acc in enumerate(available_accounts[:3], 1):
                message += f"{i}. {acc['info'][:50]}... (စိုက်ထည့်ရက်: {acc['added_date']})\n"
            if len(available_accounts) > 3:
                message += f"...နှင့် {len(available_accounts) - 3} ခုထပ်ရှိ\n"
            message += "\n"
    
    keyboard = [
        [InlineKeyboardButton("📌 Main Menu", callback_data='main_menu_admin')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(message, parse_mode='Markdown', reply_markup=reply_markup)

async def admin_delete_paid_account(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် Paid VPN အကောင့်ဖျက်ရန် Command"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။ Admin မှသာအသုံးပြုနိုင်သည်။")
        return
    
    args = context.args
    if len(args) < 2:
        await update.message.reply_text(
            "⚠️ ပုံစံမှားယွင်းနေပါသည်။\n"
            "အသုံးပြုပုံ: /delpaid [plan] [အကောင့်နံပါတ်]\n"
            "plan ရွေးချယ်စရာများ: 1_month, 1_year, 2_years\n"
            "ဥပမာ: /delpaid 1_month 1"
        )
        return
    
    plan = args[0].lower()
    
    if plan not in ["1_month", "1_year", "2_years"]:
        await update.message.reply_text("❌ Plan မှားယွင်းနေပါသည်။")
        return
    
    try:
        account_number = int(args[1])
        
        # ရရှိနိုင်သော အကောင့်များစာရင်း
        available_accounts = [acc for acc in paid_accounts[plan] if acc["status"] == "available"]
        
        if not available_accounts:
            await update.message.reply_text(f"📭 {plan} အတွက် ဖျက်ရန် အကောင့်မရှိပါ။")
            return
        
        if account_number < 1 or account_number > len(available_accounts):
            await update.message.reply_text(f"❌ အကောင့်နံပါတ် {account_number} မှားယွင်းနေပါသည်။")
            return
        
        # ဖျက်ရမည့် အကောင့်
        account_to_delete = available_accounts[account_number - 1]
        account_info = account_to_delete["info"]
        
        # အကောင့်ကို list ထဲမှ ဖယ်ရှားမယ်
        for i, acc in enumerate(paid_accounts[plan]):
            if acc["info"] == account_info:
                paid_accounts[plan].pop(i)
                break
        
        save_paid_accounts(paid_accounts)
        
        plan_names = {"1_month": "1 Month", "1_year": "1 Year", "2_years": "2 Years"}
        remaining_count = len([acc for acc in paid_accounts[plan] if acc["status"] == "available"])
        
        await update.message.reply_text(
            f"✅ {plan_names[plan]} အကောင့်ကို ဖျက်ပြီးပါပြီ။\n\n"
            f"📋 **ဖျက်လိုက်သော အကောင့်:**\n`{account_info}`\n\n"
            f"📊 ကျန်ရှိ အကောင့်ပေါင်း: {remaining_count}"
        )
        
    except ValueError:
        await update.message.reply_text("❌ အကောင့်နံပါတ်သည် ဂဏန်းသာဖြစ်ရပါမည်။")

async def admin_view_pending_purchases(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် စောင့်ဆိုင်းနေသော ဝယ်ယူမှုများကြည့်ရန်"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။")
        return
    
    # စောင့်ဆိုင်းနေသော ဝယ်ယူမှုများကိုရှာမယ်
    pending_list = [p for p in pending_accounts.values() if p.get("type") == "paid_vpn_pending"]
    
    if not pending_list:
        await update.message.reply_text("📭 စောင့်ဆိုင်းနေသော ဝယ်ယူမှုမရှိပါ။")
        return
    
    message = "⏳ **စောင့်ဆိုင်းနေသော ဝယ်ယူမှုများ**\n\n"
    
    for i, purchase in enumerate(pending_list, 1):
        message += f"{i}. 👤 {purchase['first_name']} (@{purchase['username']})\n"
        message += f"   🆔 ID: `{purchase['user_id']}`\n"
        message += f"   📦 Plan: {purchase['plan']}\n"
        message += f"   💰 ငွေ: {purchase['amount']} Ks\n"
        message += f"   ⏰ {purchase['order_time']}\n\n"
    
    message += "အကောင့်ရှိပါက /sendpending [နံပါတ်] ဖြင့်ပို့ပါ။"
    
    await update.message.reply_text(message, parse_mode='Markdown')

async def admin_send_pending_account(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် စောင့်ဆိုင်းနေသော ဝယ်ယူမှုအတွက် အကောင့်ပို့ရန်"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။")
        return
    
    args = context.args
    if len(args) < 1:
        await update.message.reply_text(
            "⚠️ ပုံစံမှားယွင်းနေပါသည်။\n"
            "အသုံးပြုပုံ: /sendpending [နံပါတ်]\n"
            "ဥပမာ: /sendpending 1"
        )
        return
    
    try:
        number = int(args[0])
        
        # စောင့်ဆိုင်းနေသော ဝယ်ယူမှုများကိုရှာမယ်
        pending_list = [p for p in pending_accounts.values() if p.get("type") == "paid_vpn_pending"]
        
        if not pending_list or number < 1 or number > len(pending_list):
            await update.message.reply_text("❌ နံပါတ်မှားယွင်းနေပါသည်။")
            return
        
        purchase = pending_list[number - 1]
        context.user_data['sending_pending_for'] = purchase
        context.user_data['sending_pending_number'] = number
        
        await update.message.reply_text(
            f"📝 **စောင့်ဆိုင်းနေသော ဝယ်ယူမှု #{number} အတွက် အကောင့်အချက်အလက်များ ရိုက်ထည့်ပါ။**\n\n"
            f"👤 {purchase['first_name']} (@{purchase['username']})\n"
            f"📦 {purchase['plan']}\n\n"
            f"အကောင့်အချက်အလက်များ ရိုက်ထည့်ပြီးပါက ပို့ပေးပါ။",
            parse_mode='Markdown'
        )
        
    except ValueError:
        await update.message.reply_text("❌ နံပါတ်သည် ဂဏန်းသာဖြစ်ရပါမည်။")

# ==================== Hiddify Admin Functions ====================

async def admin_add_hiddify_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် Hiddify Key ထည့်ရန် Command"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။ Admin မှသာအသုံးပြုနိုင်သည်။")
        return
    
    args = context.args
    if len(args) < 3:
        await update.message.reply_text(
            "⚠️ **ပုံစံမှားယွင်းနေပါသည်။**\n\n"
            "**အသုံးပြုပုံ:** /addhiddify [plan] [server] [key]\n\n"
            "**plan ရွေးချယ်စရာများ:** 50gb, 100gb, 150gb\n"
            "**server ရွေးချယ်စရာများ:** japan, singapore, usa\n\n"
            "**ဥပမာ:**\n"
            "/addhiddify 50gb japan hiddify://example.com/key123"
        )
        return
    
    plan = args[0].lower()
    server = args[1].lower()
    key_info = ' '.join(args[2:])
    
    if plan not in ["50gb", "100gb", "150gb"]:
        await update.message.reply_text("❌ Plan မှားယွင်းနေပါသည်။ 50gb, 100gb, 150gb သာရွေးချယ်ပါ။")
        return
    
    if server not in ["japan", "singapore", "usa"]:
        await update.message.reply_text("❌ Server မှားယွင်းနေပါသည်။ japan, singapore, usa သာရွေးချယ်ပါ။")
        return
    
    # Key အသစ်ကို ထည့်မယ်
    hiddify_keys[plan][server].append({
        "key": key_info,
        "added_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": "available"  # available, used
    })
    save_hiddify_keys(hiddify_keys)
    
    plan_names = {"50gb": "50 GB", "100gb": "100 GB", "150gb": "150 GB"}
    server_names = {"japan": "Japan 🎌", "singapore": "Singapore 🇸🇬", "usa": "USA 🇺🇲"}
    
    available_count = len([k for k in hiddify_keys[plan][server] if k['status'] == 'available'])
    
    await update.message.reply_text(
        f"✅ Hiddify Key အသစ် ထည့်သွင်းပြီးပါပြီ။\n"
        f"📦 Plan: {plan_names[plan]}\n"
        f"🌏 Server: {server_names[server]}\n"
        f"📊 လက်ရှိရရှိနိုင်သော Key ပေါင်း: {available_count}"
    )

async def admin_list_hiddify_keys(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် Hiddify Key စာရင်းကြည့်ရန်"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။")
        return
    
    plan_names = {"50gb": "50 GB", "100gb": "100 GB", "150gb": "150 GB"}
    server_names = {"japan": "Japan 🎌", "singapore": "Singapore 🇸🇬", "usa": "USA 🇺🇲"}
    
    message = "📋 **Hiddify Keys များ**\n\n"
    
    for plan_key, plan_name in plan_names.items():
        message += f"**{plan_name}**\n"
        for server_key, server_name in server_names.items():
            available_keys = [k for k in hiddify_keys[plan_key][server_key] if k["status"] == "available"]
            used_keys = [k for k in hiddify_keys[plan_key][server_key] if k["status"] == "used"]
            
            message += f"  {server_name}:\n"
            message += f"    ✅ ရရှိနိုင်သော Key: {len(available_keys)}\n"
            message += f"    ❌ သုံးပြီးသား Key: {len(used_keys)}\n"
            
            if available_keys:
                message += "    **ရရှိနိုင်သော Keys:**\n"
                for i, key in enumerate(available_keys[:2], 1):
                    message += f"      {i}. `{key['key'][:30]}...` (စိုက်ထည့်ရက်: {key['added_date']})\n"
                if len(available_keys) > 2:
                    message += f"      ...နှင့် {len(available_keys) - 2} ခုထပ်ရှိ\n"
        message += "\n"
    
    keyboard = [
        [InlineKeyboardButton("📌 Main Menu", callback_data='main_menu_admin')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # Split long message if needed
    if len(message) > 4000:
        parts = [message[i:i+4000] for i in range(0, len(message), 4000)]
        for part in parts:
            await update.message.reply_text(part, parse_mode='Markdown')
        await update.message.reply_text("📌 Main Menu", reply_markup=reply_markup)
    else:
        await update.message.reply_text(message, parse_mode='Markdown', reply_markup=reply_markup)

async def admin_delete_hiddify_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် Hiddify Key ဖျက်ရန် Command"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။ Admin မှသာအသုံးပြုနိုင်သည်။")
        return
    
    args = context.args
    if len(args) < 3:
        await update.message.reply_text(
            "⚠️ **ပုံစံမှားယွင်းနေပါသည်။**\n\n"
            "**အသုံးပြုပုံ:** /delhiddify [plan] [server] [နံပါတ်]\n\n"
            "**plan ရွေးချယ်စရာများ:** 50gb, 100gb, 150gb\n"
            "**server ရွေးချယ်စရာများ:** japan, singapore, usa\n\n"
            "**ဥပမာ:**\n"
            "/delhiddify 50gb japan 1"
        )
        return
    
    plan = args[0].lower()
    server = args[1].lower()
    
    if plan not in ["50gb", "100gb", "150gb"]:
        await update.message.reply_text("❌ Plan မှားယွင်းနေပါသည်။")
        return
    
    if server not in ["japan", "singapore", "usa"]:
        await update.message.reply_text("❌ Server မှားယွင်းနေပါသည်။")
        return
    
    try:
        number = int(args[2])
        
        # ရရှိနိုင်သော Keys များစာရင်း
        available_keys = [k for k in hiddify_keys[plan][server] if k["status"] == "available"]
        
        if not available_keys:
            await update.message.reply_text(f"📭 {plan} - {server} အတွက် ဖျက်ရန် Key မရှိပါ။")
            return
        
        if number < 1 or number > len(available_keys):
            await update.message.reply_text(f"❌ နံပါတ် {number} မှားယွင်းနေပါသည်။")
            return
        
        # ဖျက်ရမည့် Key
        key_to_delete = available_keys[number - 1]
        key_info = key_to_delete["key"]
        
        # Key ကို list ထဲမှ ဖယ်ရှားမယ်
        for i, k in enumerate(hiddify_keys[plan][server]):
            if k["key"] == key_info:
                hiddify_keys[plan][server].pop(i)
                break
        
        save_hiddify_keys(hiddify_keys)
        
        plan_names = {"50gb": "50 GB", "100gb": "100 GB", "150gb": "150 GB"}
        server_names = {"japan": "Japan 🎌", "singapore": "Singapore 🇸🇬", "usa": "USA 🇺🇲"}
        
        remaining_count = len([k for k in hiddify_keys[plan][server] if k["status"] == "available"])
        
        await update.message.reply_text(
            f"✅ Hiddify Key ကို ဖျက်ပြီးပါပြီ။\n\n"
            f"📦 Plan: {plan_names[plan]}\n"
            f"🌏 Server: {server_names[server]}\n"
            f"📋 **ဖျက်လိုက်သော Key:**\n`{key_info}`\n\n"
            f"📊 ကျန်ရှိ Key ပေါင်း: {remaining_count}"
        )
        
    except ValueError:
        await update.message.reply_text("❌ နံပါတ်သည် ဂဏန်းသာဖြစ်ရပါမည်။")

async def admin_view_hiddify_orders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် Hiddify မှာယူမှုများကြည့်ရန်"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။")
        return
    
    if not hiddify_orders:
        await update.message.reply_text("📭 စောင့်ဆိုင်းနေသော Hiddify မှာယူမှုမရှိပါ။")
        return
    
    message = "⏳ **စောင့်ဆိုင်းနေသော Hiddify မှာယူမှုများ**\n\n"
    
    order_list = []
    for order_id, order_data in hiddify_orders.items():
        if order_data.get("status") == "pending":
            order_list.append((order_id, order_data))
    
    if not order_list:
        await update.message.reply_text("📭 စောင့်ဆိုင်းနေသော Hiddify မှာယူမှုမရှိပါ။")
        return
    
    for i, (order_id, order) in enumerate(order_list, 1):
        message += f"{i}. 👤 {order['first_name']} (@{order['username']})\n"
        message += f"   🆔 ID: `{order['user_id']}`\n"
        message += f"   📦 Plan: {order['plan']}\n"
        message += f"   🌏 Server: {order['server']}\n"
        message += f"   💰 ငွေ: {order['amount']} Ks\n"
        message += f"   ⏰ {order['order_time']}\n\n"
    
    message += "Key ရှိပါက /sendhiddify [နံပါတ်] ဖြင့်ပို့ပါ။"
    
    keyboard = [
        [InlineKeyboardButton("📌 Main Menu", callback_data='main_menu_admin')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(message, parse_mode='Markdown', reply_markup=reply_markup)

async def admin_send_hiddify_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် စောင့်ဆိုင်းနေသော Hiddify မှာယူမှုအတွက် Key ပို့ရန်"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။")
        return
    
    args = context.args
    if len(args) < 1:
        await update.message.reply_text(
            "⚠️ ပုံစံမှားယွင်းနေပါသည်။\n"
            "အသုံးပြုပုံ: /sendhiddify [နံပါတ်]\n"
            "ဥပမာ: /sendhiddify 1"
        )
        return
    
    try:
        number = int(args[0])
        
        # စောင့်ဆိုင်းနေသော Hiddify မှာယူမှုများကိုရှာမယ်
        order_list = []
        for order_id, order_data in hiddify_orders.items():
            if order_data.get("status") == "pending":
                order_list.append((order_id, order_data))
        
        if not order_list or number < 1 or number > len(order_list):
            await update.message.reply_text("❌ နံပါတ်မှားယွင်းနေပါသည်။")
            return
        
        order_id, order = order_list[number - 1]
        context.user_data['sending_hiddify_for'] = order
        context.user_data['sending_hiddify_number'] = number
        context.user_data['sending_hiddify_order_id'] = order_id
        
        await update.message.reply_text(
            f"📝 **စောင့်ဆိုင်းနေသော Hiddify မှာယူမှု #{number} အတွက် Key ရိုက်ထည့်ပါ။**\n\n"
            f"👤 {order['first_name']} (@{order['username']})\n"
            f"📦 {order['plan']}\n"
            f"🌏 {order['server']}\n\n"
            f"Hiddify Key ကို ရိုက်ထည့်ပြီးပါက ပို့ပေးပါ။",
            parse_mode='Markdown'
        )
        
    except ValueError:
        await update.message.reply_text("❌ နံပါတ်သည် ဂဏန်းသာဖြစ်ရပါမည်။")

# ==================== Free VPN Request Handler ====================

async def handle_free_vpn_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Free VPN တောင်းဆိုမှုကို အလိုအလျောက်ကိုင်တွယ်ရန်"""
    query = update.callback_query
    user = query.from_user
    user_id = str(user.id)
    
    # ယနေ့ ရက်စွဲ
    today = datetime.now().strftime('%Y-%m-%d')
    
    # ဒီနေ့ တောင်းဆိုပြီးလားစစ်ဆေးမယ်
    today_requests = [acc for acc in free_accounts["1year"] 
                     if acc.get("used_by") == user_id and 
                     acc.get("used_date", "").startswith(today)]
    
    if today_requests:
        # ဒီနေ့ တောင်းဆိုပြီးသားဆိုရင်
        await query.edit_message_text(
            text="""⚠️ ယနေ့အတွက် တောင်းဆိုပြီးပါပြီ။

🎁 Free VPN ကို တစ်ရက်လျှင် တစ်ကြိမ်သာ ရယူနိုင်ပါသည်။

မနက်ဖြန်ကျမှ ပြန်လည်တောင်းဆိုနိုင်ပါသည်။

📌 Main Menu ပြန်သွားရန် အောက်ပါခလုပ်ကိုနှိပ်ပါ။""",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')
            ]]),
            parse_mode='Markdown'
        )
        return
    
    # ရရှိနိုင်သော Free အကောင့်ရှိလားစစ်ဆေးမယ်
    available_accounts = [acc for acc in free_accounts["1year"] if acc["status"] == "available"]
    
    if not available_accounts:
        # အကောင့်မရှိရင် စောင့်ဆိုင်းစာရင်းထဲထည့်မယ်
        request_id = f"FREE_VPN_{datetime.now().strftime('%Y%m%d%H%M%S')}_{user_id}"
        
        pending_accounts[request_id] = {
            "type": "free_vpn",
            "user_id": user_id,
            "username": user.username,
            "first_name": user.first_name,
            "plan": "1 Year Free VPN",
            "status": "pending",
            "request_date": today,
            "request_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        save_pending_accounts(pending_accounts)
        
        await query.edit_message_text(
            text="""⏳ **ယာယီအကောင့်ပြတ်လပ်နေပါသည်။**

🎁 လက်ရှိ Free VPN အကောင့်များ ပြတ်လပ်နေပါသည်။
သင်၏တောင်းဆိုမှုကို မှတ်တမ်းတင်ထားပါသည်။

✅ အကောင့်ရရှိသည်နှင့် Admin မှ အမြန်ဆုံးပို့ပေးပါမည်။

ကျေးဇူးပြု၍ ခဏစောင့်ဆိုင်းပေးပါ။""",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')
            ]]),
            parse_mode='Markdown'
        )
        
        # Admin ကိုအကြောင်းကြားမယ်
        await context.bot.send_message(
            chat_id=ADMIN_USER_ID,
            text=f"""🔔 **Free VPN အကောင့်ပြတ်လပ်မှုသတင်း**

👤 အသုံးပြုသူ: {user.first_name} (@{user.username})
🆔 User ID: `{user.id}`
⏰ တောင်းဆိုချိန်: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

⚠️ Free VPN အကောင့်များ ပြတ်လပ်နေပါသည်။
ကျေးဇူးပြု၍ /addfree command ဖြင့် အကောင့်အသစ်များထည့်ပေးပါ။""",
            parse_mode='Markdown'
        )
        
        # Send ntfy notification for admin
        send_ntfy_async(
            title="⚠️ Free VPN Stock Alert",
            message=f"Free VPN accounts are out of stock!\nUser: {user.first_name} (@{user.username})\nTime: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            priority=4
        )
        return
    
    # အကောင့်ရှိရင် အလိုအလျောက်ပို့မယ်
    account_to_use = available_accounts[0]  # ပထမဆုံးအကောင့်ကိုယူမယ်
    
    # အကောင့်ကို used လုပ်မယ်
    for acc in free_accounts["1year"]:
        if acc["info"] == account_to_use["info"]:
            acc["status"] = "used"
            acc["used_by"] = user_id
            acc["used_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            acc["username"] = user.username
            break
    
    save_free_accounts(free_accounts)
    
    # User ဆီကို အကောင့်အချက်အလက်များ အလိုအလျောက်ပို့မယ်
    account_info = account_to_use["info"]
    
    user_account_message = f"""🎁 **သင်၏ Express VPN Free အကောင့် အဆင်သင့်ဖြစ်ပါပြီ!**

📋 **အကောင့်အချက်အလက်များ:**
`{account_info}`

📌 **အသုံးပြုနည်း:**
1. Express VPN App ကိုဒေါင်းလုဒ်လုပ်ပါ
2. အထက်ပါ အကောင့်အချက်အလက်များဖြင့် Login ဝင်ပါ
3. ချိတ်ဆက်အသုံးပြုပါ

⚠️ အကောင့်ကို အခြားသူများနှင့် မျှဝေခြင်းမပြုရန်။
အသုံးပြုပေးသည့်အတွက် ကျေးဇူးတင်ပါသည်။

📌 Main Menu ပြန်သွားရန် အောက်ပါခလုပ်ကိုနှိပ်ပါ။"""
    
    keyboard = [[InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        text=user_account_message,
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    
    # Admin ကို အကြောင်းကြားမယ်
    remaining_accounts = len([acc for acc in free_accounts["1year"] if acc["status"] == "available"])
    
    await context.bot.send_message(
        chat_id=ADMIN_USER_ID,
        text=f"""✅ **Free VPN အကောင့် အလိုအလျောက်ပို့ပြီးပါပြီ**

👤 **လက်ခံသူ:** {user.first_name} (@{user.username})
🆔 **User ID:** `{user.id}`
⏰ **အချိန်:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

📊 **ကျန်ရှိ Free အကောင့်များ:** {remaining_accounts} ခု

📋 **ပို့လိုက်သော အကောင့်:**
`{account_info}`""",
        parse_mode='Markdown'
    )
    
    # ကျန်ရှိအကောင့် ၅ ခုအောက်ဆိုရင် Admin ကိုသတိပေးမယ်
    if remaining_accounts <= 5:
        await context.bot.send_message(
            chat_id=ADMIN_USER_ID,
            text=f"""⚠️ **သတိပေးချက် - Free VPN အကောင့်များကျန်တော့မည်**

လက်ရှိရရှိနိုင်သော Free VPN အကောင့်ပေါင်း: **{remaining_accounts}** ခုသာကျန်တော့သည်။

ကျေးဇူးပြု၍ /addfree command ဖြင့် အကောင့်အသစ်များထည့်ပေးပါ။""",
            parse_mode='Markdown'
        )
        
        # Send ntfy notification for low stock
        send_ntfy_async(
            title="⚠️ Free VPN Low Stock Alert",
            message=f"Only {remaining_accounts} Free VPN accounts remaining!\nPlease add more accounts using /addfree",
            priority=4
        )

# ==================== Hiddify Purchase Handler ====================

async def handle_hiddify_purchase(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Hiddify Key ဝယ်ယူမှုကို ကိုင်တွယ်ရန်"""
    query = update.callback_query
    user = query.from_user
    user_id = str(user.id)
    
    # callback data ကို parse လုပ်မယ် (ဥပမာ: hiddify_select_50gb_japan)
    data_parts = query.data.split('_')
    if len(data_parts) < 4:
        await query.edit_message_text("❌ တစ်ခုခုမှားယွင်းနေပါသည်။ ထပ်မံကြိုးစားပါ။")
        return
    
    plan_key = data_parts[2]  # 50gb, 100gb, 150gb
    server_key = data_parts[3]  # japan, singapore, usa
    
    plan = HIDDIFY_PRICES[plan_key]
    server = HIDDIFY_SERVERS[server_key]
    
    # မှာယူမှုအချက်အလက်များ သိမ်းမယ်
    order_id = f"HIDDIFY_{datetime.now().strftime('%Y%m%d%H%M%S')}_{user_id}"
    
    hiddify_orders[order_id] = {
        "type": "hiddify",
        "user_id": user_id,
        "username": user.username,
        "first_name": user.first_name,
        "plan": plan["name"],
        "plan_key": plan_key,
        "server": server["name"],
        "server_key": server_key,
        "amount": plan["price"],
        "status": "pending",
        "order_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    save_hiddify_orders(hiddify_orders)
    
    # ငွေလွှဲရန် ညွှန်ကြားချက် ပို့မယ်
    payment_message = f"""🔑 **Hiddify Key ဝယ်ယူမှု**

📦 **Plan:** {plan['name']}
🌏 **Server:** {server['name']}
💰 **ကျသင့်ငွေ:** {plan['price']} Ks

**ငွေလွှဲရန် အကောင့်အချက်အလက်များ:**

💳 **Wave / KPay**
📱 **ဖုန်းနံပါတ်:** `09682764695`
👤 **အကောင့်အမည်:** Ko Thant Zin

**ငွေလွှဲပြီးပါက အောက်ပါအဆင့်များအတိုင်း ဆောင်ရွက်ပါ။**

1. **ငွေလွှဲပြေစာကို ရိုက်ကူးပါ** (Screenshot)
2. **အောက်ပါခလုပ်ကိုနှိပ်ပြီး ပြေစာပို့ပေးပါ**
3. **Admin မှ စစ်ဆေးပြီးပါက Key ကို ပို့ပေးပါမည်**

✅ **အရေးကြီး:** ငွေလွှဲပြီးပါက ပြေစာပုံကို ချက်ချင်းပို့ပေးပါ။"""
    
    keyboard = [
        [InlineKeyboardButton("📤 ငွေလွှဲပြေစာပို့ရန်", callback_data='send_receipt')],
        [InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        text=payment_message,
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    
    # Admin ကို အကြောင်းကြားမယ်
    await context.bot.send_message(
        chat_id=ADMIN_USER_ID,
        text=f"""🆕 **Hiddify မှာယူမှုအသစ်**

👤 **အသုံးပြုသူ:** {user.first_name} (@{user.username})
🆔 **User ID:** `{user.id}`
📦 **Plan:** {plan['name']}
🌏 **Server:** {server['name']}
💰 **ငွေပမာဏ:** {plan['price']} Ks
⏰ **အချိန်:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

💡 ငွေလွှဲပြေစာကို စောင့်ဆိုင်းနေပါသည်။

**Key ပို့ရန်:** /sendhiddify [နံပါတ်]
**မှာယူမှုများကြည့်ရန်:** /hiddifyorders""",
        parse_mode='Markdown'
    )
    
    # Send ntfy notification for new Hiddify order
    send_ntfy_async(
        title="🆕 New Hiddify Order",
        message=f"User: {user.first_name} (@{user.username})\nPlan: {plan['name']}\nServer: {server['name']}\nAmount: {plan['price']} Ks",
        priority=3
    )

# ==================== Paid VPN Purchase Handler (Auto Account) ====================

async def handle_paid_vpn_purchase_auto(update: Update, context: ContextTypes.DEFAULT_TYPE, plan_key: str):
    """Paid VPN ဝယ်ယူမှုကို ကိုင်တွယ်ရန် - အကောင့်ရှိရင် အလိုအလျောက်ပို့မယ်"""
    query = update.callback_query
    user = query.from_user
    user_id = str(user.id)
    
    plan = VPN_PRICES[plan_key]
    current_balance = user_balances.get(user_id, 0)
    
    # ငွေလုံလောက်မှုစစ်ဆေးမယ်
    if current_balance < plan["price"]:
        # ငွေမလုံလောက်ရင်
        need_amount = plan["price"] - current_balance
        fail_message = f"""❌ ငွေမလုံလောက်ပါ။

📦 **Express VPN {plan['name']}**
💰 လိုအပ်သောငွေ: {plan['price']} Ks
💳 သင်၏လက်ကျန်: {current_balance} Ks
💸 လိုငွေ: {need_amount} Ks

ကျေးဇူးပြု၍ ငွေဖြည့်ပြီးမှ ပြန်လည်ဝယ်ယူပါ။"""
        
        keyboard = [
            [InlineKeyboardButton("💰 ငွေဖြည့်ရန်", callback_data='top_up')],
            [InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            text=fail_message,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        return
    
    # ရရှိနိုင်သော အကောင့်ရှိလားစစ်ဆေးမယ်
    available_accounts = [acc for acc in paid_accounts[plan["plan_key"]] if acc["status"] == "available"]
    
    if not available_accounts:
        # အကောင့်မရှိရင် စောင့်ဆိုင်းစာရင်းထဲထည့်မယ်
        order_id = f"VPN_PENDING_{datetime.now().strftime('%Y%m%d%H%M%S')}_{user_id}"
        
        pending_accounts[order_id] = {
            "type": "paid_vpn_pending",
            "user_id": user_id,
            "username": user.username,
            "first_name": user.first_name,
            "plan": plan["name"],
            "amount": plan["price"],
            "status": "pending",
            "order_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        save_pending_accounts(pending_accounts)
        
        # User ကို စောင့်ဆိုင်းခိုင်းမယ်
        wait_message = f"""⏳ **ယာယီအကောင့်ပြတ်လပ်နေပါသည်။**

📦 **Express VPN {plan['name']}** အတွက် လက်ရှိအကောင့်များ ပြတ်လပ်နေပါသည်။
သင်၏မှာယူမှုကို မှတ်တမ်းတင်ထားပါသည်။

💰 သင်၏လက်ကျန်ငွေ **{plan['price']} Ks** ကိုတော့ ချက်ချင်းဖြတ်တော့မည်မဟုတ်ပါ။
✅ အကောင့်ရရှိသည်နှင့် ငွေဖြတ်ပြီး အကောင့်အချက်အလက်များ ပို့ပေးပါမည်။

ကျေးဇူးပြု၍ ခဏစောင့်ဆိုင်းပေးပါ။"""
        
        keyboard = [[InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            text=wait_message,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        
        # Admin ကိုအကြောင်းကြားမယ်
        await context.bot.send_message(
            chat_id=ADMIN_USER_ID,
            text=f"""🔔 **Paid VPN အကောင့်ပြတ်လပ်မှုသတင်း**

👤 အသုံးပြုသူ: {user.first_name} (@{user.username})
🆔 User ID: `{user.id}`
📦 Plan: {plan['name']}
💰 ငွေပမာဏ: {plan['price']} Ks
⏰ တောင်းဆိုချိန်: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

⚠️ {plan['name']} အတွက် အကောင့်များ ပြတ်လပ်နေပါသည်။
ကျေးဇူးပြု၍ /addpaid command ဖြင့် အကောင့်အသစ်များထည့်ပေးပါ။
စောင့်ဆိုင်းနေသော ဝယ်ယူမှုများကိုကြည့်ရန် /pending ကိုသုံးပါ။""",
            parse_mode='Markdown'
        )
        
        # Send ntfy notification for out of stock
        send_ntfy_async(
            title="⚠️ Paid VPN Out of Stock",
            message=f"{plan['name']} accounts are out of stock!\nUser: {user.first_name} (@{user.username})\nAmount: {plan['price']} Ks",
            priority=4
        )
        return
    
    # အကောင့်ရှိရင် အလိုအလျောက်ပို့မယ်
    account_to_use = available_accounts[0]  # ပထမဆုံးအကောင့်ကိုယူမယ်
    
    # အကောင့်ကို used လုပ်မယ်
    for acc in paid_accounts[plan["plan_key"]]:
        if acc["info"] == account_to_use["info"]:
            acc["status"] = "used"
            acc["used_by"] = user_id
            acc["used_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            acc["username"] = user.username
            break
    
    save_paid_accounts(paid_accounts)
    
    # ငွေဖြတ်မယ်
    new_balance = current_balance - plan["price"]
    user_balances[user_id] = new_balance
    user_balances[user_id + '_updated'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_balances(user_balances)
    
    # User ဆီကို အကောင့်အချက်အလက်များ အလိုအလျောက်ပို့မယ်
    account_info = account_to_use["info"]
    
    user_account_message = f"""🔑 **သင်၏ Express VPN အကောင့် အဆင်သင့်ဖြစ်ပါပြီ!**

🛒 **ဝယ်ယူမှုအသေးစိတ်:**
📦 Plan: {plan['name']}
💰 ကျသင့်ငွေ: {plan['price']} Ks
💳 လက်ကျန်လက်ကျန်: {new_balance} Ks

📋 **အကောင့်အချက်အလက်များ:**
`{account_info}`

📌 **အသုံးပြုနည်း:**
1. Express VPN App ကိုဒေါင်းလုဒ်လုပ်ပါ
2. အထက်ပါ အကောင့်အချက်အလက်များဖြင့် Login ဝင်ပါ
3. ချိတ်ဆက်အသုံးပြုပါ

⚠️ အကောင့်ကို အခြားသူများနှင့် မျှဝေခြင်းမပြုရန်။
အသုံးပြုပေးသည့်အတွက် ကျေးဇူးတင်ပါသည်။

📌 Main Menu ပြန်သွားရန် အောက်ပါခလုပ်ကိုနှိပ်ပါ။"""
    
    keyboard = [[InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        text=user_account_message,
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    
    # Admin ကို အကြောင်းကြားမယ်
    remaining_accounts = len([acc for acc in paid_accounts[plan["plan_key"]] if acc["status"] == "available"])
    
    await context.bot.send_message(
        chat_id=ADMIN_USER_ID,
        text=f"""✅ **Paid VPN အကောင့် အလိုအလျောက်ပို့ပြီးပါပြီ**

👤 **လက်ခံသူ:** {user.first_name} (@{user.username})
🆔 **User ID:** `{user.id}`
📦 **Plan:** {plan['name']}
💰 **ငွေပမာဏ:** {plan['price']} Ks
💳 **လက်ကျန်လက်ကျန်:** {new_balance} Ks
⏰ **အချိန်:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

📊 **ကျန်ရှိ {plan['name']} အကောင့်များ:** {remaining_accounts} ခု

📋 **ပို့လိုက်သော အကောင့်:**
`{account_info}`""",
        parse_mode='Markdown'
    )
    
    # ကျန်ရှိအကောင့် ၃ ခုအောက်ဆိုရင် Admin ကိုသတိပေးမယ်
    if remaining_accounts <= 3:
        await context.bot.send_message(
            chat_id=ADMIN_USER_ID,
            text=f"""⚠️ **သတိပေးချက် - {plan['name']} အကောင့်များကျန်တော့မည်**

လက်ရှိရရှိနိုင်သော {plan['name']} အကောင့်ပေါင်း: **{remaining_accounts}** ခုသာကျန်တော့သည်။

ကျေးဇူးပြု၍ /addpaid {plan['plan_key']} [အကောင့်အချက်အလက်] ဖြင့် အကောင့်အသစ်များထည့်ပေးပါ။""",
            parse_mode='Markdown'
        )
        
        # Send ntfy notification for low stock
        send_ntfy_async(
            title=f"⚠️ {plan['name']} Low Stock Alert",
            message=f"Only {remaining_accounts} {plan['name']} accounts remaining!\nPlease add more accounts using /addpaid {plan['plan_key']}",
            priority=4
        )

# ==================== Top-up Functions ====================

async def admin_topup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin အတွက် ငွေဖြည့်ရန် Command"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ ခွင့်မပြုပါ။ Admin မှသာအသုံးပြုနိုင်သည်။")
        return
    
    args = context.args
    if len(args) < 2:
        await update.message.reply_text(
            "⚠️ ပုံစံမှားယွင်းနေပါသည်။\n"
            "အသုံးပြုပုံ: /topup [user_id] [ငွေပမာဏ]\n"
            "ဥပမာ: /topup 6931544887 2500"
        )
        return
    
    try:
        target_user_id = int(args[0])
        amount = int(args[1])
        
        keyboard = [
            [InlineKeyboardButton("✅ ငွေဖြည့်ပြီးပါပြီ", callback_data=f'confirm_topup_{target_user_id}_{amount}')],
            [InlineKeyboardButton("❌ မလုပ်တော့ပါ", callback_data='main_menu_admin')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            f"🔍 User ID {target_user_id} ကို {amount} ကျပ် ဖြည့်ရန် သေချာပါသလား?\n\n"
            f"အတည်ပြုရန် အောက်ပါခလုပ်ကိုနှိပ်ပါ။",
            reply_markup=reply_markup
        )
        
    except ValueError:
        await update.message.reply_text("❌ User ID နှင့် ငွေပမာဏသည် ဂဏန်းသာဖြစ်ရပါမည်။")

# ==================== Message Handlers ====================

async def handle_receipt_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ငွေလွှဲပြေစာလက်ခံရန်"""
    user = update.effective_user
    
    if context.user_data.get('awaiting_receipt'):
        message = update.message
        receipt_id = f"receipt_{user.id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        # ငွေပမာဏကို စာသားထဲမှ ရှာဖွေရန်
        amount = "Unknown"
        if message.text:
            numbers = re.findall(r'\b\d+\b', message.text)
            if numbers:
                amount = numbers[0]
        
        # စောင့်ဆိုင်းနေသော ငွေဖြည့်မှုအဖြစ် သိမ်းမယ်
        pending_topups[receipt_id] = {
            "user_id": str(user.id),
            "username": user.username,
            "first_name": user.first_name,
            "amount": amount,
            "text": message.text if message.text else "ပြေစာပုံ",
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "has_photo": bool(message.photo)
        }
        save_pending_topups(pending_topups)
        
        # ဒီပြေစာက Hiddify အတွက်လား စစ်ဆေးမယ်
        is_hiddify = False
        hiddify_order_id = None
        for oid, order in hiddify_orders.items():
            if order.get("user_id") == str(user.id) and order.get("status") == "pending":
                is_hiddify = True
                hiddify_order_id = oid
                break
        
        # Admin ကိုပို့ရန်စာသား
        if is_hiddify:
            admin_message = f"""🔔 **Hiddify - ငွေလွှဲပြေစာအသစ်ရရှိပါသည်**

👤 **အသုံးပြုသူ:** {user.first_name} (@{user.username})
🆔 **User ID:** `{user.id}`

📝 **စာသား:** {message.text if message.text else 'ပြေစာပုံ'}
💰 **ငွေပမာဏ:** {amount} Ks
⏰ **အချိန်:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

💡 **Hiddify Key ပို့ရန်:** 
/sendhiddify [နံပါတ်]"""
        else:
            admin_message = f"""🔔 **Reseller Bot - ငွေလွှဲပြေစာအသစ်ရရှိပါသည်**

👤 **အသုံးပြုသူ:** {user.first_name} (@{user.username})
🆔 **User ID:** `{user.id}`

📝 **စာသား:** {message.text if message.text else 'ပြေစာပုံ'}
💰 **ငွေပမာဏ:** {amount} Ks
⏰ **အချိန်:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

💡 **ငွေဖြည့်ရန်:** 
`/topup {user.id} [ငွေပမာဏ]`"""
        
        # Admin ကို ပို့မယ်
        if message.photo:
            photo = message.photo[-1]
            await context.bot.send_photo(
                chat_id=ADMIN_USER_ID,
                photo=photo.file_id,
                caption=admin_message,
                parse_mode='Markdown'
            )
        else:
            await context.bot.send_message(
                chat_id=ADMIN_USER_ID,
                text=admin_message,
                parse_mode='Markdown'
            )
        
        # Admin ကို ခလုပ်ပါတဲ့ Message ထပ်ပို့မယ်
        keyboard = []
        if is_hiddify:
            keyboard = [
                [InlineKeyboardButton("🔑 Hiddify Key ချက်ချင်းပို့ရန်", callback_data=f'quick_hiddify_{user.id}')],
                [InlineKeyboardButton("📋 Hiddify မှာယူမှုများကြည့်ရန်", callback_data='view_hiddify_orders')]
            ]
        else:
            keyboard = [
                [InlineKeyboardButton("💰 ငွေချက်ချင်းဖြည့်ရန်", callback_data=f'quick_topup_{user.id}')],
                [InlineKeyboardButton("📋 စောင့်ဆိုင်းစာရင်းကြည့်ရန်", callback_data='view_all_pending')]
            ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await context.bot.send_message(
            chat_id=ADMIN_USER_ID,
            text="အထက်ပါ ငွေလွှဲပြေစာအတွက် လုပ်ဆောင်ရန်:",
            reply_markup=reply_markup
        )
        
        # Send ntfy notification for new payment receipt
        send_ntfy_async(
            title="💰 New Payment Receipt",
            message=f"User: {user.first_name} (@{user.username})\nAmount: {amount} Ks\nType: {'Hiddify' if is_hiddify else 'Top-up'}",
            priority=3
        )
        
        # User ကို ပြန်ကြေညာချက်
        keyboard_user = [[InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]]
        reply_markup_user = InlineKeyboardMarkup(keyboard_user)
        
        await update.message.reply_text(
            "✅ ကျေးဇူးတင်ပါတယ်။ သင်၏ငွေလွှဲပြေစာကို လက်ခံရရှိပါသည်။\n"
            "Admin မှ စစ်ဆေးပြီးပါက အမြန်ဆုံးငွေဖြည့်/Key ပို့ပေးပါမည်။\n\n"
            "📌 Main Menu ပြန်သွားရန် အောက်ပါခလုပ်ကိုနှိပ်ပါ။",
            reply_markup=reply_markup_user
        )
        
        context.user_data['awaiting_receipt'] = False
        return True
    return False

async def handle_admin_account_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin က အကောင့်အချက်အလက်များ လက်ခံရယူပြီး User ကိုပို့ရန် (စောင့်ဆိုင်းနေသော ဝယ်ယူမှုများအတွက်)"""
    user = update.effective_user
    
    if user.id != ADMIN_USER_ID:
        return
    
    # Hiddify Key ပို့ရန်
    if 'sending_hiddify_for' in context.user_data:
        order = context.user_data['sending_hiddify_for']
        number = context.user_data.get('sending_hiddify_number', 1)
        order_id = context.user_data.get('sending_hiddify_order_id', '')
        key_info = update.message.text
        
        target_user_id = int(order["user_id"])
        plan = order["plan"]
        server = order["server"]
        amount = order.get("amount", "N/A")
        
        # User ဆီကို Key ပို့မယ်
        user_key_message = f"""🔑 **သင်၏ Hiddify Key အဆင်သင့်ဖြစ်ပါပြီ!**

🛒 **မှာယူမှုအသေးစိတ်:**
📦 Plan: {plan}
🌏 Server: {server}
💰 ကျသင့်ငွေ: {amount} Ks

📋 **Hiddify Key:**
`{key_info}`

📌 **အသုံးပြုနည်း:**
1. Hiddify App ကိုဒေါင်းလုဒ်လုပ်ပါ
2. အထက်ပါ Key ကို Import လုပ်ပါ (သို့) ကူးထည့်ပါ
3. ချိတ်ဆက်အသုံးပြုပါ

⚠️ Key ကို အခြားသူများနှင့် မျှဝေခြင်းမပြုရန်။
အသုံးပြုပေးသည့်အတွက် ကျေးဇူးတင်ပါသည်။

📌 Main Menu ပြန်သွားရန် /start ကိုနှိပ်ပါ။"""
        
        try:
            await context.bot.send_message(
                chat_id=target_user_id,
                text=user_key_message,
                parse_mode='Markdown'
            )
            
            # မှာယူမှုကို completed လုပ်မယ်
            if order_id and order_id in hiddify_orders:
                hiddify_orders[order_id]["status"] = "completed"
                hiddify_orders[order_id]["completed_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                hiddify_orders[order_id]["key_sent"] = key_info
                save_hiddify_orders(hiddify_orders)
            
            # Admin ကို အောင်မြင်ကြောင်း ပြန်ကြားမယ်
            await update.message.reply_text(
                f"✅ Hiddify Key ကို User (ID: {target_user_id}) ထံ အောင်မြင်စွာပို့ပြီးပါပြီ။\n"
                f"📦 Plan: {plan}\n"
                f"🌏 Server: {server}"
            )
            
            # Send ntfy notification for completed order
            send_ntfy_async(
                title="✅ Hiddify Order Completed",
                message=f"Key sent to: {order['first_name']} (@{order['username']})\nPlan: {plan}\nServer: {server}",
                priority=2
            )
            
        except Exception as e:
            await update.message.reply_text(
                f"❌ User ဆီသို့ စာမပို့နိုင်ပါ။ User က Bot ကို စတင်အသုံးပြုထားခြင်းရှိမရှိစစ်ဆေးပါ။\nError: {str(e)}"
            )
        
        # Clear user data
        del context.user_data['sending_hiddify_for']
        del context.user_data['sending_hiddify_number']
        del context.user_data['sending_hiddify_order_id']
        return
    
    # VPN အကောင့်ပို့ရန် (အရင် code အတိုင်း)
    if 'sending_pending_for' in context.user_data:
        purchase = context.user_data['sending_pending_for']
        number = context.user_data.get('sending_pending_number', 1)
        account_info = update.message.text
        
        target_user_id = int(purchase["user_id"])
        plan = purchase["plan"]
        amount = purchase.get("amount", "N/A")
        
        # User ဆီကို အကောင့်အချက်အလက်များ ပို့မယ်
        user_account_message = f"""🔑 **သင်၏ Express VPN အကောင့် အဆင်သင့်ဖြစ်ပါပြီ!**

🛒 **ဝယ်ယူမှုအသေးစိတ်:**
📦 Plan: {plan}
💰 ကျသင့်ငွေ: {amount} Ks

📋 **အကောင့်အချက်အလက်များ:**
`{account_info}`

📌 **အသုံးပြုနည်း:**
1. Express VPN App ကိုဒေါင်းလုဒ်လုပ်ပါ
2. အထက်ပါ အကောင့်အချက်အလက်များဖြင့် Login ဝင်ပါ
3. ချိတ်ဆက်အသုံးပြုပါ

⚠️ အကောင့်ကို အခြားသူများနှင့် မျှဝေခြင်းမပြုရန်။
အသုံးပြုပေးသည့်အတွက် ကျေးဇူးတင်ပါသည်။

📌 Main Menu ပြန်သွားရန် /start ကိုနှိပ်ပါ။"""
        
        try:
            await context.bot.send_message(
                chat_id=target_user_id,
                text=user_account_message,
                parse_mode='Markdown'
            )
            
            # ငွေဖြတ်မယ်
            current_balance = user_balances.get(str(target_user_id), 0)
            new_balance = current_balance - int(amount)  # ငွေဖြတ်မယ်
            user_balances[str(target_user_id)] = new_balance
            user_balances[str(target_user_id) + '_updated'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            save_balances(user_balances)
            
            # Admin ကို အောင်မြင်ကြောင်း ပြန်ကြားမယ်
            await update.message.reply_text(
                f"✅ အကောင့်အချက်အလက်များကို User (ID: {target_user_id}) ထံ အောင်မြင်စွာပို့ပြီးပါပြီ။\n"
                f"💰 ငွေပမာဏ {amount} Ks ကိုလည်း ဖြတ်ပြီးပါပြီ။"
            )
            
            # ပြီးမြောက်သော မှာယူမှုကို pending list မှဖယ်မယ်
            order_id_to_delete = None
            for oid, odata in pending_accounts.items():
                if odata.get("user_id") == str(target_user_id) and odata.get("type") == "paid_vpn_pending":
                    order_id_to_delete = oid
                    break
            
            if order_id_to_delete:
                del pending_accounts[order_id_to_delete]
                save_pending_accounts(pending_accounts)
            
            # Send ntfy notification
            send_ntfy_async(
                title="✅ VPN Order Completed",
                message=f"Account sent to: {purchase['first_name']} (@{purchase['username']})\nPlan: {plan}\nAmount: {amount} Ks",
                priority=2
            )
            
        except Exception as e:
            await update.message.reply_text(
                f"❌ User ဆီသို့ စာမပို့နိုင်ပါ။ User က Bot ကို စတင်အသုံးပြုထားခြင်းရှိမရှိစစ်ဆေးပါ။\nError: {str(e)}"
            )
        
        # Clear user data
        del context.user_data['sending_pending_for']
        if 'sending_pending_number' in context.user_data:
            del context.user_data['sending_pending_number']

# ==================== Callback Query Handler ====================

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Callback Query အားလုံးကို ကိုင်တွယ်ရန်"""
    query = update.callback_query
    user = query.from_user
    await query.answer()
    
    # Contact Admin
    if query.data == 'contact_admin':
        admin_contact = f"Admin ကိုဆက်သွယ်ရန်: @minkhant8792 သို့မဟုတ် /contact ကိုနှိပ်ပါ"
        
        keyboard = [
            [InlineKeyboardButton("👤 Admin ကိုဆက်သွယ်ရန်", url="https://t.me/minkhant8792")],
            [InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            text=f"Admin ကိုဆက်သွယ်ရန် အောက်ပါလင့်ခ်ကိုနှိပ်ပါ:\n\n{admin_contact}",
            reply_markup=reply_markup
        )
    
    # New Button: Report Error
    elif query.data == 'report_error':
        await handle_report_error(update, context)
    
    # New Button: How to Buy
    elif query.data == 'how_to_buy':
        await handle_how_to_buy(update, context)
    
    # Top Up
    elif query.data == 'top_up':
        top_up_message = """💰 ငွေဖြည့်ရန် အတွက် အောက်ပါအဆင့်များကိုလုပ်ဆောင်ပါ:

1. အောက်ပါအကောင့်များသို့ ငွေလွှဲပါ:
   - Wave Money: 09682764695
   - KBZPay: 09682764695
   - Account Name - Thant Zin Maung

2. ငွေလွှဲပြီးပါက 'ငွေလွှဲပြေစာပို့ရန်' ခလုပ်ကိုနှိပ်ပါ

3. ပြေစာပုံကို ပို့ပေးပါ

အနည်းဆုံးငွေဖြည့်ပမာဏ: 1000 ကျပ်"""
        
        keyboard = [[InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(top_up_message, reply_markup=reply_markup)
    
    # Send Receipt
    elif query.data == 'send_receipt':
        receipt_message = """📤 ငွေလွှဲပြေစာပို့ရန်:

ကျေးဇူးပြု၍ အောက်ပါအချက်အလက်များနဲ့အတူ ပြေစာပုံကို ပို့ပေးပါ:

1. ငွေလွှဲသည့်ဘဏ်/နည်းလမ်း
2. ငွေလွှဲသည့်အကောင့်နံပါတ်
3. ငွေပမာဏ
4. ငွေလွှဲသည့်ရက်စွဲနှင့်အချိန်
5. Transaction ID/Reference Number

များပါ‌သည့်‌ပြေစာကို အောက်မှာပို့ပေးပါ။"""
        
        keyboard = [[InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(receipt_message, reply_markup=reply_markup)
        context.user_data['awaiting_receipt'] = True
    
    # Check Balance
    elif query.data == 'check_balance':
        user_id = str(user.id)
        balance = user_balances.get(user_id, 0)
        
        balance_message = f"""💳 သင်၏လက်ကျန်ငွေ

👤 အမည်: {user.first_name}
🆔 User ID: {user.id}
💰 လက်ကျန်ငွေ: {balance} ကျပ်

📅 နောက်ဆုံးပြင်ဆင်ချိန်: {user_balances.get(user_id + '_updated', 'ယခုမှစတင်')}"""
        
        keyboard = [[InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(balance_message, reply_markup=reply_markup)
    
    # Hiddify Menu
    elif query.data == 'hiddify_menu':
        await show_hiddify_menu(update, context)
    
    # Hiddify Purchase (Plan & Server Combined)
    elif query.data.startswith('hiddify_select_'):
        await handle_hiddify_purchase(update, context)
    
    # VPN Prices
    elif query.data == 'vpn_prices':
        await show_vpn_prices(update, context)
    
    # VPN Purchase (Auto Account)
    elif query.data == 'vpn_1month':
        await handle_paid_vpn_purchase_auto(update, context, '1_month')
    elif query.data == 'vpn_1year':
        await handle_paid_vpn_purchase_auto(update, context, '1_year')
    elif query.data == 'vpn_2years':
        await handle_paid_vpn_purchase_auto(update, context, '2_years')
    
    # Free VPN Menu
    elif query.data == 'free_vpn_menu':
        await show_free_vpn_menu(update, context)
    elif query.data == 'request_free_1year':
        await handle_free_vpn_request(update, context)
    
    # View Hiddify Orders
    elif query.data == 'view_hiddify_orders':
        if user.id != ADMIN_USER_ID:
            await query.answer("⛔ ခွင့်မပြုပါ။", show_alert=True)
            return
        
        await admin_view_hiddify_orders(update, context)
    
    # Quick Hiddify
    elif query.data.startswith('quick_hiddify_'):
        if user.id != ADMIN_USER_ID:
            await query.answer("⛔ ခွင့်မပြုပါ။", show_alert=True)
            return
        
        target_user_id = query.data.replace('quick_hiddify_', '')
        
        # ဒီ user အတွက် pending hiddify order ရှိလားရှာမယ်
        order_found = False
        for order_id, order in hiddify_orders.items():
            if order.get("user_id") == target_user_id and order.get("status") == "pending":
                order_found = True
                break
        
        if order_found:
            await query.edit_message_text(
                f"🔑 User ID {target_user_id} အတွက် Hiddify Key ပို့ရန်:\n\n"
                f"ပထမဆုံး /hiddifyorders နဲ့ မှာယူမှုစာရင်းကြည့်ပါ။\n"
                f"ပြီးရင် /sendhiddify [နံပါတ်] နဲ့ Key ပို့ပါ။"
            )
        else:
            await query.edit_message_text(
                f"❌ User ID {target_user_id} အတွက် စောင့်ဆိုင်းနေသော Hiddify မှာယူမှုမရှိပါ။"
            )
    
    # Confirm Topup
    elif query.data.startswith('confirm_topup_'):
        parts = query.data.split('_')
        if len(parts) >= 4:
            target_user_id = parts[2]
            amount = int(parts[3])
            
            current_balance = user_balances.get(target_user_id, 0)
            new_balance = current_balance + amount
            user_balances[target_user_id] = new_balance
            user_balances[target_user_id + '_updated'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            save_balances(user_balances)
            
            # စောင့်ဆိုင်းနေသော ငွေဖြည့်မှုမှ ဖယ်ရှားမယ်
            receipt_id = f"receipt_{target_user_id}_{datetime.now().strftime('%Y%m%d')}"
            if receipt_id in pending_topups:
                del pending_topups[receipt_id]
                save_pending_topups(pending_topups)
            
            success_message = f"""✅ ငွေဖြည့်ခြင်း အောင်မြင်ပါသည်!

သင့်အကောင့်ကို {amount} ကျပ် အောင်မြင်စွာ ဖြည့်သွင်းပြီးပါပြီ။

💰 လက်ကျန်ငွေ: {new_balance} ကျပ်

ကျေးဇူးပြု၍ ငွေလက်ခံရရှိကြောင်း စစ်ဆေးပေးပါ။
အသုံးပြုပေးသည့်အတွက် ကျေးဇူးတင်ပါသည်။

📌 Main Menu ပြန်သွားရန် /start ကိုနှိပ်ပါ။"""
            
            try:
                await context.bot.send_message(
                    chat_id=int(target_user_id),
                    text=success_message
                )
                
                await query.edit_message_text(
                    f"✅ User ID {target_user_id} ကို {amount} ကျပ် အောင်မြင်စွာ ဖြည့်သွင်းပြီးပါပြီ။\n\n"
                    f"အသုံးပြုသူဆီသို့ စာရောက်ရှိသွားပါပြီ။\n"
                    f"လက်ကျန်ငွေ: {new_balance} ကျပ်"
                )
                
                # Send ntfy notification for topup
                send_ntfy_async(
                    title="✅ Top-up Completed",
                    message=f"User ID: {target_user_id}\nAmount: {amount} Ks\nNew Balance: {new_balance} Ks",
                    priority=2
                )
                
            except Exception as e:
                await query.edit_message_text(
                    f"⚠️ User ID {target_user_id} ကို စာမပို့နိုင်ပါ။\n"
                    f"အကြောင်းအရင်း: User က Bot ကို စတင်အသုံးပြုထားခြင်းမရှိသေးပါ။\n\n"
                    f"သို့သော် ငွေဖြည့်ခြင်းကိုတော့ ပြုလုပ်ပြီးဖြစ်ပါသည်။\n"
                    f"လက်ကျန်ငွေ: {new_balance} ကျပ်"
                )
    
    # View All Pending Topups
    elif query.data == 'view_all_pending':
        if user.id != ADMIN_USER_ID:
            await query.answer("⛔ ခွင့်မပြုပါ။", show_alert=True)
            return
        
        if not pending_topups:
            await query.edit_message_text("📭 စောင့်ဆိုင်းနေသော ငွေဖြည့်မှုမရှိပါ။")
            return
        
        message = "📋 **စောင့်ဆိုင်းနေသော ငွေဖြည့်မှုအားလုံး:**\n\n"
        
        for receipt_id, data in pending_topups.items():
            message += f"🆔 **{data['user_id']}** - {data['first_name']}\n"
            message += f"📝 {data.get('text', 'ပြေစာပုံ')}\n"
            message += f"⏰ {data['time']}\n"
            message += f"💡 /topup {data['user_id']} [ငွေပမာဏ]\n\n"
        
        keyboard = [[InlineKeyboardButton("📌 Main Menu", callback_data='main_menu_admin')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            text=message,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
    
    # Quick Topup
    elif query.data.startswith('quick_topup_'):
        if user.id != ADMIN_USER_ID:
            await query.answer("⛔ ခွင့်မပြုပါ။", show_alert=True)
            return
        
        target_user_id = query.data.replace('quick_topup_', '')
        await query.edit_message_text(
            f"💰 User ID {target_user_id} အတွက် ငွေပမာဏထည့်ရန်:\n\n"
            f"/topup {target_user_id} [ငွေပမာဏ]"
        )
    
    # Main Menu
    elif query.data in ['main_menu', 'main_menu_admin']:
        await show_main_menu(update, context, user.first_name)
    
    # Broadcast Confirmation
    elif query.data == 'confirm_broadcast':
        await handle_broadcast_confirmation(update, context, is_test=False)
    elif query.data == 'test_broadcast':
        await handle_broadcast_confirmation(update, context, is_test=True)
    elif query.data == 'cancel_broadcast':
        if 'broadcast_text' in context.user_data:
            del context.user_data['broadcast_text']
        if 'total_users' in context.user_data:
            del context.user_data['total_users']
        await query.edit_message_text(
            "❌ သတိပေးချက်စာ ပို့ခြင်းကို ပယ်ဖျက်လိုက်ပါသည်။",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("📌 Main Menu", callback_data='main_menu_admin')
            ]])
        )

# ==================== Main Command Handlers ====================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/start command handler"""
    await show_main_menu(update, context)
    
    # Admin ဆိုရင် စောင့်ဆိုင်းနေတဲ့ ငွေဖြည့်မှုတွေကို ပြမယ်
    user = update.effective_user
    if user.id == ADMIN_USER_ID:
        if pending_topups:
            await show_pending_topups(update, context)

async def show_pending_topups(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """စောင့်ဆိုင်းနေသော ငွေဖြည့်မှုများကို ပြသရန်"""
    if not pending_topups:
        return
    
    message = "📋 **စောင့်ဆိုင်းနေသော ငွေဖြည့်မှုများ:**\n\n"
    
    for receipt_id, data in list(pending_topups.items())[:5]:
        message += f"🆔 {data['user_id']} - {data['first_name']}\n"
        message += f"💰 ငွေပမာဏ: {data.get('amount', 'Unknown')}\n"
        message += f"⏰ {data['time']}\n\n"
    
    keyboard = [[InlineKeyboardButton("📋 အားလုံးကြည့်ရန်", callback_data='view_all_pending')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.message.reply_text(message, parse_mode='Markdown', reply_markup=reply_markup)
    else:
        await update.message.reply_text(message, parse_mode='Markdown', reply_markup=reply_markup)

async def contact_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/contact command handler"""
    keyboard = [
        [InlineKeyboardButton("👤 Admin ကိုဆက်သွယ်ရန်", url="https://t.me/minkhant8792")],
        [InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "Admin ကိုဆက်သွယ်ရန် အောက်ပါလင့်ခ်ကိုနှိပ်ပါ:",
        reply_markup=reply_markup
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Message အားလုံးကို ကိုင်တွယ်ရန်"""
    user = update.effective_user
    
    # Admin ဆီက အကောင့်အချက်အလက်စာတွေကို စစ်ဆေးမယ်
    if user.id == ADMIN_USER_ID:
        await handle_admin_account_message(update, context)
        return
    
    # ငွေလွှဲပြေစာ လက်ခံရန်
    if await handle_receipt_message(update, context):
        return
    
    # အခြားစာများ
    keyboard = [[InlineKeyboardButton("📌 Main Menu", callback_data='main_menu')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "ကျေးဇူးပြု၍ /start ကိုနှိပ်ပြီး မီနူးကိုဖွင့်ပါ။",
        reply_markup=reply_markup
    )

# ==================== Main Function ====================

def main():
    """Bot စတင်ရန်"""
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Command Handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("contact", contact_admin))
    application.add_handler(CommandHandler("topup", admin_topup))
    application.add_handler(CommandHandler("addfree", admin_add_free_account))
    application.add_handler(CommandHandler("listfree", admin_list_free_accounts))
    application.add_handler(CommandHandler("delfree", admin_delete_free_account))
    application.add_handler(CommandHandler("addpaid", admin_add_paid_account))
    application.add_handler(CommandHandler("listpaid", admin_list_paid_accounts))
    application.add_handler(CommandHandler("delpaid", admin_delete_paid_account))
    application.add_handler(CommandHandler("pending", admin_view_pending_purchases))
    application.add_handler(CommandHandler("sendpending", admin_send_pending_account))
    
    # Hiddify Admin Commands
    application.add_handler(CommandHandler("addhiddify", admin_add_hiddify_key))
    application.add_handler(CommandHandler("listhiddify", admin_list_hiddify_keys))
    application.add_handler(CommandHandler("delhiddify", admin_delete_hiddify_key))
    application.add_handler(CommandHandler("hiddifyorders", admin_view_hiddify_orders))
    application.add_handler(CommandHandler("sendhiddify", admin_send_hiddify_key))
    
    # Broadcast Commands
    application.add_handler(CommandHandler("broadcast", admin_broadcast))
    application.add_handler(CommandHandler("msg", admin_broadcast_to_user))
    
    # Callback Query Handler
    application.add_handler(CallbackQueryHandler(button_callback))
    
    # Message Handler
    application.add_handler(MessageHandler(filters.TEXT | filters.PHOTO, handle_message))
    
    print("=" * 50)
    print("🤖 Reseller Bot စတင်နေပါပြီ...")
    print("=" * 50)
    print("\n📋 Admin Commands:")
    print("  /topup [user_id] [ငွေပမာဏ] - ငွေဖြည့်ရန်")
    print("  /addfree [အကောင့်အချက်အလက်] - Free VPN အကောင့်အသစ်ထည့်ရန်")
    print("  /listfree - Free VPN အကောင့်စာရင်းကြည့်ရန်")
    print("  /delfree [နံပါတ်] - Free VPN အကောင့်ဖျက်ရန်")
    print("  /addpaid [plan] [အကောင့်အချက်အလက်] - Paid VPN အကောင့်အသစ်ထည့်ရန်")
    print("  /listpaid - Paid VPN အကောင့်စာရင်းကြည့်ရန်")
    print("  /delpaid [plan] [နံပါတ်] - Paid VPN အကောင့်ဖျက်ရန်")
    print("  /pending - စောင့်ဆိုင်းနေသော ဝယ်ယူမှုများကြည့်ရန်")
    print("  /sendpending [နံပါတ်] - စောင့်ဆိုင်းနေသော ဝယ်ယူမှုအတွက် အကောင့်ပို့ရန်")
    print("\n🔑 Hiddify Admin Commands:")
    print("  /addhiddify [plan] [server] [key] - Hiddify Key အသစ်ထည့်ရန်")
    print("  /listhiddify - Hiddify Key စာရင်းကြည့်ရန်")
    print("  /delhiddify [plan] [server] [နံပါတ်] - Hiddify Key ဖျက်ရန်")
    print("  /hiddifyorders - Hiddify မှာယူမှုများကြည့်ရန်")
    print("  /sendhiddify [နံပါတ်] - Hiddify Key ပို့ရန်")
    print("\n📢 Broadcast Commands:")
    print("  /broadcast [စာသား] - User အားလုံးကို သတိပေးချက်စာပို့ရန်")
    print("  /msg [user_id] [စာသား] - User တစ်ယောက်ချင်းစီကို စာပို့ရန်")
    print("\n📁 ဖိုင်များ:")
    print(f"  {BALANCE_FILE} - ငွေလက်ကျန်များ")
    print(f"  {PENDING_ACCOUNTS_FILE} - စောင့်ဆိုင်းနေသော အကောင့်များ")
    print(f"  {PENDING_TOPUPS_FILE} - စောင့်ဆိုင်းနေသော ငွေဖြည့်မှုများ")
    print(f"  {FREE_ACCOUNTS_FILE} - Free VPN အကောင့်များ")
    print(f"  {PAID_ACCOUNTS_FILE} - Paid VPN အကောင့်များ")
    print(f"  {HIDDIFY_KEYS_FILE} - Hiddify Keys များ")
    print(f"  {HIDDIFY_ORDERS_FILE} - Hiddify မှာယူမှုများ")
    print("\n🔔 ntfy Notification:")
    print(f"  Server: {NTFY_SERVER}")
    print(f"  Topic: {NTFY_TOPIC}")
    print("  Download ntfy app on your phone and subscribe to the topic above!")
    print("=" * 50)
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()