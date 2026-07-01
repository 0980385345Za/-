import json
import os
import random
import re
import sys
import subprocess
from datetime import datetime
import requests
import disnake
from disnake.ext import commands

# --- AUTO-INSTALLER SYSTEM (จากโค้ดชุดที่ 2) ---
def install_and_import(package_name, import_name):
    try:
        __import__(import_name)
    except ImportError:
        print(f"[*] SYSTEM: กำลังติดตั้งโมดูลที่ขาดหายไป ({package_name})... รอสักครู่")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", package_name])
            print(f"[*] SYSTEM: ติดตั้ง {package_name} สำเร็จแล้ว!")
        except subprocess.CalledProcessError as e:
            print(f"[-] SYSTEM: ไม่สามารถติดตั้ง {package_name} ได้อัตโนมัติ: {e}")
            sys.exit(1)

# ตรวจสอบและติดตั้งโมดูลที่จำเป็นสำหรับ AI
install_and_import("google-genai", "google")
from google import genai

# ================= ⚙️ SETUP CONFIG =================
TOKEN = "MTUyMDQyNzgyNzYyNTg1Mjk5MA.GXE6Dw.g4f3e-6CNKOL5LkCOVv7WSrH3bjaxcMfGfCGEA"  # ⚠️ ใส่ Token ของบอทคุณตรงนี้
TARGET_WALLET_PHONE = "0980385345"  # 📱 ใส่เบอร์ TrueMoney Wallet ของคุณ
LOG_DEPOSIT_CHANNEL_ID = 1520745849318019183    # ⚠️ ใส่ ID ห้อง Log เติมเงิน
LOG_BUY_CHANNEL_ID = 1501481920146571378        # ⚠️ ใส่ ID ห้อง Log ซื้อสินค้า / ซื้อยศ
LOG_STOCK_ALERT_CHANNEL_ID = 1507016576753340427  # 📢 ใส่ ID ห้องสำหรับประกาศแจ้งเตือนเติมสต็อกสินค้าใหม่

SUPPORT_IMAGE_URL = "https://media.discordapp.net/attachments/1485214751842762913/1520778430235414600/434033542917f123.png?ex=6a426ec8&is=6a411d48&hm=43ba341de20a9d1ac366b11dfdc4e7b5a3c99555af1f303e7d8e65fcbb232546&=&format=webp&quality=lossless&width=1872&height=749"
SHOP_IMAGE_URL = "https://media.discordapp.net/attachments/1485214751842762913/1520778430235414600/434033542917f123.png?ex=6a426ec8&is=6a411d48&hm=43ba341de20a9d1ac366b11dfdc4e7b5a3c99555af1f303e7d8e65fcbb232546&=&format=webp&quality=lossless&width=1872&height=749"

EMOJI_DEPOSIT = "💰"         
EMOJI_CHECK_MONEY = "🪙"     
EMOJI_RECHECK = "🔄"         
EMOJI_BUY_ROLE = "👑"        

# --- CONFIGURATION FOR AI (จากโค้ดชุดที่ 2) ---
GEMINI_API_KEYS = [
    'AIzaSyA9pNBtXc7EQ7BliFCvAlAjyyDlBGe4Ltg',
    'AIzaSyDqsy6tlpt6jGfMpivUb-tSe81pYFg-2wE',
    'AIzaSyBieK23kO-zu-MvO7SBNBxf3dnqURxpam0'
]
current_key_index = 0
TARGET_CHANNEL_ID = 1520300914995494992  # ID ห้องที่ต้องการให้ AI ตอบ

generation_config = {
    "temperature": 0.7,
    "top_p": 0.9,
    "top_k": 40,
    "max_output_tokens": 2048,
}

system_prompt = (
    "คุณคือผู้เชี่ยวชาญด้านการเขียนโค้ดและการพัฒนาซอฟต์แวร์ "
    "ให้คำแนะนำและช่วยเหลือผู้ใช้ในการแก้ปัญหาทางเทคนิคอย่างมีประสิทธิภาพ "
    "กรุณาตอบเป็นภาษาไทยเป็นหลัก หากมีการขอโค้ด ให้เขียนโค้ดที่สมบูรณ์ใน Code Block (```) "
    "และอธิบายการทำงานสั้นๆ ให้เข้าใจง่าย"
)
# =========================================================

USERS_FILE = "users.json"
SHOP_FILE = "shop_data.json"

def load_users():
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except: pass
    return {"users": {}}

def save_users(data):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def load_shop():
    default_shop = {
        "categories": {}, 
        "products": {}, 
        "role_categories": {}, 
        "roles": {},
        "orders": {} 
    }
    if os.path.exists(SHOP_FILE):
        try:
            with open(SHOP_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                for key in default_shop:
                    if key not in data:
                        data[key] = default_shop[key]
                return data
        except: pass
    return default_shop

def save_shop(data):
    with open(SHOP_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

user_db = load_users()
shop_db = load_shop()

def get_user_data(user_id: str):
    if user_id not in user_db["users"]:
        user_db["users"][user_id] = {"balance": 0.0, "total_deposit": 0.0}
        save_users(user_db)
    return user_db["users"][user_id]

# สลับมาใช้ InteractionBot ที่เปิดใช้ Message Content เพื่อให้ระบบ AI อ่านข้อความได้
bot = commands.InteractionBot(intents=disnake.Intents.all())

# --- GEMINI SETUP FUNCTION ---
client = None
def setup_gemini():
    global current_key_index, client
    while current_key_index < len(GEMINI_API_KEYS):
        api_key = GEMINI_API_KEYS[current_key_index]
        if api_key.startswith("YOUR_API") or api_key.startswith("YOUR_GEMINI"):
            current_key_index += 1
            continue
            
        try:
            # ใช้โครงสร้าง Client และวิธีการทำงานร่วมกับโมเดลรูปแบบใหม่ทั้งหมดตามที่คุณกำหนด
            client = genai.Client(api_key=api_key)
            print(f"[*] AUTO-SELECTED AI MODEL: gemini-2.5-flash (ใช้คีย์ที่ {current_key_index + 1})")
            return True
        except Exception as e:
            print(f"[*] API KEY ที่ {current_key_index + 1} ใช้งานไม่ได้: {e}")
            current_key_index += 1
            
    print("❌ 沒有 API Key ไหนใช้งานได้เลย!")
    return False

if not setup_gemini():
    print("โปรดใส่ API Keys ให้ถูกต้องในตัวแปร GEMINI_API_KEYS")

# ==================== FUNCTIONS & EVENTS ====================

@bot.event
async def on_ready():
    print(f"บอทออนไลน์แล้วในชื่อ: {bot.user} (ID: {bot.user.id})")

def create_shop_components():
    global shop_db
    shop_db = load_shop()
    options = []
    is_disabled = False
    if shop_db["categories"]:
        for cat_id, cat_name in shop_db["categories"].items():
            options.append(disnake.SelectOption(label=cat_name, value=f"cat_{cat_id}", description="คลิกเพื่อดูสินค้าในหมวดหมู่นี้", emoji="📁"))
    else:
        options.append(disnake.SelectOption(label="ยังไม่มีหมวดหมู่สินค้า", value="none"))
        is_disabled = True
        
    select = disnake.ui.Select(placeholder="🛒 เลือกดูหมวดหมู่สินค้าที่นี่", custom_id="shop_select_category", options=options, disabled=is_disabled)
    btn_deposit = disnake.ui.Button(label="เติมเงิน", style=disnake.ButtonStyle.green, custom_id="btn_deposit", emoji=EMOJI_DEPOSIT)
    btn_check = disnake.ui.Button(label="เช็คเงิน", style=disnake.ButtonStyle.grey, custom_id="btn_check", emoji=EMOJI_CHECK_MONEY)
    btn_recheck = disnake.ui.Button(label="รีเช็คเมนู", style=disnake.ButtonStyle.red, custom_id="btn_recheck", emoji=EMOJI_RECHECK)
    btn_buy_role = disnake.ui.Button(label="ซื้อยศ", style=disnake.ButtonStyle.blurple, custom_id="btn_buy_role", emoji=EMOJI_BUY_ROLE)
    
    return [
        disnake.ui.ActionRow(select), 
        disnake.ui.ActionRow(btn_deposit, btn_check, btn_recheck), 
        disnake.ui.ActionRow(btn_buy_role)
    ]

class DepositModal(disnake.ui.Modal):
    def __init__(self):
        components = [
            disnake.ui.TextInput(
                label="ลิงก์ซองอั่งเปา TrueMoney Wallet",
                placeholder="[https://gift.truemoney.com/campaign/?v=](https://gift.truemoney.com/campaign/?v=)...",
                custom_id="voucher_url",
                style=disnake.TextInputStyle.short,
                required=True
            )
        ]
        super().__init__(title="เติมเงินผ่านซองอั่งเปา", custom_id="deposit_modal", components=components)

    async def callback(self, inter: disnake.ModalInteraction):
        await inter.response.defer(ephemeral=True)
        url = inter.text_values["voucher_url"]
        user_id = str(inter.author.id)
        match = re.search(r"v=([a-zA-Z0-9]+)", url)
        if not match:
            await inter.edit_original_message(content="❌ รูปแบบลิงก์ซองอั่งเปาไม่ถูกต้อง")
            return
            
        voucher_code = match.group(1)
        tmn_url = f"[https://gift.truemoney.com/campaign/v1/vouchers/](https://gift.truemoney.com/campaign/v1/vouchers/){voucher_code}/redeem"
        payload = {"mobile": TARGET_WALLET_PHONE, "voucher_hash": voucher_code}
        headers = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
        
        try:
            res = requests.post(tmn_url, json=payload, headers=headers, timeout=10)
            res_data = res.json()
            if res.status_code == 200 and res_data.get("status", {}).get("code") == "SUCCESS":
                amount = float(res_data["data"]["voucher"]["redeemed_amount_baht"])
                global user_db
                user_db = load_users()
                u_data = get_user_data(user_id)
                u_data["balance"] += amount
                u_data["total_deposit"] += amount
                save_users(user_db)
                
                await inter.edit_original_message(content=f"✅ เติมเงินสำเร็จ ยอดเงินเพิ่มเข้าบัญชีจำนวน **{amount}** บาทแล้วครับ!")
                log_channel = bot.get_channel(LOG_DEPOSIT_CHANNEL_ID)
                if log_channel:
                    embed = disnake.Embed(title="📥 Log เติมเงินสำเร็จ", color=disnake.Color.green())
                    embed.add_field(name="ผู้เติม", value=inter.author.mention, inline=True)
                    embed.add_field(name="จำนวนเงิน", value=f"{amount} บาท", inline=True)
                    await log_channel.send(embed=embed)
            else:
                reason = res_data.get("status", {}).get("message", "ซองใช้งานไม่ได้")
                await inter.edit_original_message(content=f"❌ เติมเงินไม่สำเร็จ: {reason}")
        except Exception as e:
            await inter.edit_original_message(content=f"❌ เกิดข้อผิดพลาด: {str(e)}")

@bot.event
async def on_button_click(inter: disnake.MessageInteraction):
    custom_id = inter.component.custom_id
    user_id = str(inter.author.id)
    global user_db, shop_db
    user_db = load_users()
    shop_db = load_shop()
    u_data = get_user_data(user_id)
    current_time = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    
    if custom_id == "btn_deposit":
        await inter.response.send_modal(modal=DepositModal())
    elif custom_id == "btn_check":
        u_data = get_user_data(user_id)
        embed = disnake.Embed(title="💳 ข้อมูลกระเป๋าเงินของคุณ", description=f"**💵 ยอดเงินคงเหลือ:** `{u_data['balance']}` บาท\n**📊 ยอดเติมสะสมทั้งหมด:** `{u_data['total_deposit']}` บาท", color=0x00ffcc)
        await inter.response.send_message(embed=embed, ephemeral=True)
    elif custom_id == "btn_recheck":
        await inter.response.defer()
        embed = disnake.Embed(title="🛒 ยินดีต้อนรับสู่ร้านค้า", description="เลือกซื้อสินค้า หรือ ซื้อยศวีไอพี จากเมนูด้านล่าง", color=disnake.Color.purple())
        embed.set_image(url=SHOP_IMAGE_URL)
        await inter.edit_original_message(embed=embed, components=create_shop_components())
    elif custom_id == "btn_buy_role":
        options = []
        if shop_db["role_categories"]:
            for r_cat_id, r_cat_name in shop_db["role_categories"].items():
                options.append(disnake.SelectOption(label=r_cat_name, value=f"rcat_{r_cat_id}", description="คลิกเพื่อดูสินค้าในหมวดหมู่นี้", emoji="📁"))
        else:
            options.append(disnake.SelectOption(label="ยังไม่มีหมวดหมู่ยศ", value="none"))
        select_role = disnake.ui.Select(placeholder="👑 เลือกยศที่ต้องการ", custom_id="select_role_category", options=options)
        await inter.response.send_message(embed=disnake.Embed(title="👑 ระบบร้านขายยศ VIP", color=0xffaa00), components=[select_role], ephemeral=True)
        
    elif custom_id == "btn_check_orders":
        user_orders = shop_db.get("orders", {}).get(user_id, [])
        success_items = [o for o in user_orders if o.get("status") == "ส่งของสำเร็จ"]
        pending_items = [o for o in user_orders if o.get("status") == "กำลังดำเนินการ"]
        error_items = [o for o in user_orders if o.get("status") == "ติดปัญหาโปรดติดต่อแอดมิน"]
        
        status_options = [
            disnake.SelectOption(label="🟢 หมวดหมู่: ส่งของสำเร็จ", value="menu_cat_success", description=f"มีสินค้าทั้งหมด {len(success_items)} ชิ้น"),
            disnake.SelectOption(label="🟡 หมวดหมู่: กำลังดำเนินการ", value="menu_cat_pending", description=f"มีสินค้าทั้งหมด {len(pending_items)} ชิ้น"),
            disnake.SelectOption(label="🔴 หมวดหมู่: ติดปัญหาโปรดติดต่อแอดมิน", value="menu_cat_error", description=f"มีสินค้าทั้งหมด {len(error_items)} ชิ้น")
        ]
        
        select_menu = disnake.ui.Select(placeholder="🔍 เลือกหมวดหมู่สถานะเพื่อดูรายชื่อสินค้าของคุณ", custom_id="select_order_category_root", options=status_options)
        embed = disnake.Embed(title="📦 นี่คือออเดอร์ทั้งหมดของคุณ !!", description="โปรดกดเลือกหมวดหมู่สถานะด้านล่างเพื่อตรวจสอบรายชื่อสินค้าที่คุณซื้อครับ", color=disnake.Color.blue())
        await inter.response.send_message(embed=embed, components=[select_menu], ephemeral=True)

    elif custom_id.startswith("confirm_buyprod_"):
        await inter.response.defer(ephemeral=True)
        p_id = custom_id.replace("confirm_buyprod_", "")
        product = shop_db["products"].get(p_id)
        
        if not product or product.get("stock", 0) <= 0:
            await inter.edit_original_message(content="❌ สินค้าหมดหรือไม่มีอยู่ในระบบแล้วครับ", embed=None, components=[])
            return
        price = product["price"]
        if u_data["balance"] < price:
            await inter.edit_original_message(content=f"❌ ยอดเงินไม่เพียงพอ (ต้องการ {price} บาท เงินของคุณมี {u_data['balance']} บาท)", embed=None, components=[])
            return
            
        u_data["balance"] -= price
        product["stock"] -= 1
        
        if user_id not in shop_db["orders"]:
            shop_db["orders"][user_id] = []
        
        order_data = {
            "item_name": product["name"], "price": price, "time": current_time, "status": "ส่งของสำเร็จ", "details": f"ลิงก์รับสินค้า: {product['link']}"
        }
        shop_db["orders"][user_id].append(order_data)
        save_users(user_db)
        save_shop(shop_db)
        
        dm_embed = disnake.Embed(title="📦 รายละเอียดการจัดส่งสินค้า", color=disnake.Color.green())
        dm_embed.description = f"**ชื่อคนซื้อ:** {inter.author.mention}\n**สินค้า:** {product['name']}\n**เวลา:** {current_time}\n\n🔗 **ลิงก์รับสินค้า:** {product['link']}"
        try: await inter.author.send(embed=dm_embed)
        except: pass
        
        await inter.edit_original_message(content="🎉 ซื้อสินค้าสำเร็จ! บอทได้ส่งของและบันทึกประวัติออเดอร์ในระบบซัพพอร์ตเรียบร้อยแล้วครับ", embed=None, components=[])
        
        log_channel = bot.get_channel(LOG_BUY_CHANNEL_ID)
        if log_channel:
            log_embed = disnake.Embed(title="🛒 [LOG] ซื้อสินค้าสำเร็จ", color=disnake.Color.teal(), timestamp=datetime.now())
            log_embed.add_field(name="👤 ผู้ซื้อ", value=f"{inter.author.name} ({inter.author.mention})", inline=True)
            log_embed.add_field(name="📦 สินค้าที่ซื้อ", value=product['name'], inline=True)
            log_embed.add_field(name="💵 ยอดเงินที่หัก", value=f"{price} บาท", inline=True)
            log_embed.add_field(name="📉 ยอดคงเหลือ", value=f"{u_data['balance']} บาท", inline=True)
            await log_channel.send(embed=log_embed)

    elif custom_id.startswith("confirm_buyrole_"):
        await inter.response.defer(ephemeral=True)
        r_id = custom_id.replace("confirm_buyrole_", "")
        role_info = shop_db["roles"].get(r_id)
        if not role_info: return
        price = role_info["price"]
        
        if u_data["balance"] < price:
            await inter.edit_original_message(content=f"❌ ยอดเงินไม่เพียงพอในการซื้อยศนี้ (ต้องการ {price} บาท เงินของคุณมี {u_data['balance']} บาท)", embed=None, components=[])
            return
        guild = inter.guild
        role_obj = guild.get_role(int(role_info["role_id"]))
        if not role_obj:
            await inter.edit_original_message(content="❌ ไม่พบยศนี้ในเซิร์ฟเวอร์ โปรดแจ้งแอดมิน", embed=None, components=[])
            return
            
        try:
            await inter.author.add_roles(role_obj)
            u_data["balance"] -= price
            if user_id not in shop_db["orders"]:
                shop_db["orders"][user_id] = []
            shop_db["orders"][user_id].append({
                "item_name": f"ยศ VIP: {role_info['name']}", "price": price, "time": current_time, "status": "ส่งของสำเร็จ", "details": f"ไอดีรหัสยศ: {role_info['role_id']}"
            })
            save_users(user_db)
            save_shop(shop_db)
            
            dm_embed = disnake.Embed(title="👑 รายละเอียดการซื้อยศสำเร็จ", color=disnake.Color.gold())
            dm_embed.description = f"**ชื่อคนซื้อ:** {inter.author.mention}\n**เวลา:** {current_time}\n\n✨ **ยศได้ถูกเพิ่มเข้าโปรไฟล์ของคุณในเซิร์ฟเวอร์เรียบร้อยแล้ว!**"
            try: await inter.author.send(embed=dm_embed)
            except: pass
            
            await inter.edit_original_message(content=f"🎉 คุณได้รับยศ {role_obj.mention} เรียบร้อยแล้วครับ!", embed=None, components=[])
            
            log_channel = bot.get_channel(LOG_BUY_CHANNEL_ID)
            if log_channel:
                log_embed = disnake.Embed(title="👑 [LOG] ซื้อยศ VIP สำเร็จ", color=disnake.Color.gold(), timestamp=datetime.now())
                log_embed.add_field(name="👤 ผู้ซื้อ", value=f"{inter.author.name} ({inter.author.mention})", inline=True)
                log_embed.add_field(name="🏅 ยศที่ได้รับ", value=role_obj.mention, inline=True)
                log_embed.add_field(name="💵 ยอดเงินที่หัก", value=f"{price} บาท", inline=True)
                log_embed.add_field(name="📉 ยอดคงเหลือ", value=f"{u_data['balance']} บาท", inline=True)
                await log_channel.send(embed=log_embed)
        except Exception as e:
            await inter.edit_original_message(content=f"❌ บอทไม่มีสิทธิ์ให้ยศนี้ หรือเกิดข้อผิดพลาด: {str(e)}", embed=None, components=[])

    elif custom_id == "cancel_buy_process":
        await inter.response.defer(ephemeral=True)
        await inter.edit_original_message(content="❌ คุณได้ยกเลิกรายการสั่งซื้อเรียบร้อยแล้วครับน้า", embed=None, components=[])

@bot.listen("on_dropdown")
async def dropdown_listener(inter: disnake.MessageInteraction):
    custom_id = inter.component.custom_id
    selected_value = inter.values[0]
    user_id = str(inter.author.id)
    global user_db, shop_db
    user_db = load_users()
    shop_db = load_shop()
    u_data = get_user_data(user_id)
    current_time = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    
    if custom_id == "select_order_category_root":
        await inter.response.defer(ephemeral=True)
        user_orders = shop_db.get("orders", {}).get(user_id, [])
        status_map = {"menu_cat_success": "ส่งของสำเร็จ", "menu_cat_pending": "กำลังดำเนินการ", "menu_cat_error": "ติดปัญหาโปรดติดต่อแอดมิน"}
        target_status = status_map.get(selected_value)
        filtered_items = [o for o in user_orders if o.get("status") == target_status]
        prod_options = []
        is_disabled = False
        
        if not filtered_items:
            prod_options.append(disnake.SelectOption(label="❌ ไม่มีสินค้า (ในหมวดหมู่นี้)", value="no_item_selected", description="คุณยังไม่มีประวัติสินค้าในหมวดหมู่นี้ครับน้า"))
            is_disabled = True
        else:
            for i, ord_info in enumerate(filtered_items):
                prod_options.append(disnake.SelectOption(label=f"{ord_info['item_name']}", value=f"view_ord_{target_status}_{i}", description=f"💰 ราคา: {ord_info['price']} บาท | 📦 คงเหลือ: ส่งของสำเร็จแล้ว", emoji="🛒"))
            
        select_item = disnake.ui.Select(placeholder=f"📋 รายชื่อสินค้าในหมวดหมู่ [{target_status}]", custom_id="select_final_order_item", options=prod_options, disabled=is_disabled)
        embed = disnake.Embed(title=f"📋 หมวดหมู่สถานะ: {target_status}", description="หากมีรายชื่อสินค้าแสดงขึ้นมา น้าสามารถกดเลือกที่ชื่อสินค้าตัวนั้นเพื่อดูข้อมูลรับของ/ลิงก์ย้อนหลังได้เลยครับ", color=disnake.Color.orange())
        await inter.edit_original_message(embed=embed, components=[select_item])

    elif custom_id == "select_final_order_item":
        await inter.response.defer(ephemeral=True)
        if selected_value == "no_item_selected":
            await inter.edit_original_message(content="❌ ไม่มีข้อมูลสินค้าให้ตรวจสอบครับ")
            return
            
        parts = selected_value.replace("view_ord_", "").split("_")
        status_name = parts[0]
        item_idx = int(parts[1])
        
        user_orders = shop_db.get("orders", {}).get(user_id, [])
        filtered_items = [o for o in user_orders if o.get("status") == status_name]
        
        if item_idx < len(filtered_items):
            target_order = filtered_items[item_idx]
            embed = disnake.Embed(title=f"📦 รายละเอียดออเดอร์: {target_order['item_name']}", color=disnake.Color.green())
            embed.add_field(name="💵 ราคาที่ซื้อ", value=f"{target_order['price']} บาท", inline=True)
            embed.add_field(name="⏳ สถานะปัจจุบัน", value=f"`{target_order['status']}`", inline=True)
            embed.add_field(name="📅 วันเวลาที่สั่งซื้อ", value=target_order['time'], inline=False)
            embed.add_field(name="🔑 ข้อมูลจัดส่ง / ลิงก์รับของ", value=f"```{target_order['details']}```", inline=False)
            await inter.edit_original_message(embed=embed)
        else:
            await inter.edit_original_message(content="❌ ไม่พบข้อมูลออเดอร์นี้ในระบบ")

    elif custom_id == "shop_select_category":
        cat_id = selected_value.replace("cat_", "")
        prod_options = []
        for p_id, p_info in shop_db["products"].items():
            if p_info["category"] == cat_id:
                stock_count = p_info.get("stock", 0)
                prod_options.append(disnake.SelectOption(
                    label=p_info['name'], 
                    value=f"buyprod_{p_id}", 
                    description=f"💰 ราคา: {p_info['price']} บาท | 📦 คงเหลือ: {stock_count} รายการ",
                    emoji="🛒"
                ))
        if not prod_options:
            await inter.response.send_message("❌ หมวดหมู่นี้ยังไม่มีสินค้าวางจำหน่าย", ephemeral=True)
            return
        select_prod = disnake.ui.Select(placeholder="🛒 เลือกสินค้าเพื่อดูหน้าต่างยืนยัน", custom_id="buy_product_select", options=prod_options)
        await inter.response.send_message("เลือกสินค้าที่คุณต้องการซื้อ:", components=[select_prod], ephemeral=True)

    elif custom_id == "select_role_category":
        rcat_id = selected_value.replace("rcat_", "")
        role_options = []
        for r_id, r_info in shop_db["roles"].items():
            if r_info["category"] == rcat_id:
                role_options.append(disnake.SelectOption(
                    label=r_info['name'], 
                    value=f"buyrole_{r_id}",
                    description=f"💰 ราคา: {r_info['price']} บาท | 📦 คงเหลือ: ไม่จำกัดรายการ",
                    emoji="👑"
                ))
        if not role_options:
            await inter.response.send_message("❌ หมวดหมู่นี้ยังไม่มีระบบยศวางจำหน่าย", ephemeral=True)
            return
        select_role_item = disnake.ui.Select(placeholder="👑 เลือกยศเพื่อดูหน้าต่างยืนยัน", custom_id="buy_role_select", options=role_options)
        await inter.response.send_message("เลือกยศ VIP ที่คุณต้องการซื้อ:", components=[select_role_item], ephemeral=True)

    elif custom_id == "buy_product_select":
        p_id = selected_value.replace("buyprod_", "")
        product = shop_db["products"].get(p_id)
        if not product: return
        
        embed = disnake.Embed(title="⚠️ ยืนยันการสั่งซื้อสินค้า", description=f"คุณต้องการซื้อสินค้า **{product['name']}** ในราคา **{product['price']}** บาท ใช่หรือไม่?", color=disnake.Color.yellow())
        btn_confirm = disnake.ui.Button(label="ยืนยันการซื้อ", style=disnake.ButtonStyle.green, custom_id=f"confirm_buyprod_{p_id}")
        btn_cancel = disnake.ui.Button(label="ยกเลิกการซื้อ", style=disnake.ButtonStyle.red, custom_id="cancel_buy_process")
        await inter.response.send_message(embed=embed, components=[btn_confirm, btn_cancel], ephemeral=True)

    elif custom_id == "buy_role_select":
        r_id = selected_value.replace("buyrole_", "")
        role_info = shop_db["roles"].get(r_id)
        if not role_info: return
        
        embed = disnake.Embed(title="⚠️ ยืนยันการสั่งซื้อยศ VIP", description=f"คุณต้องการซื้อยศ **{role_info['name']}** ในราคา **{role_info['price']}** บาท ใช่หรือไม่?", color=disnake.Color.yellow())
        btn_confirm = disnake.ui.Button(label="ยืนยันการซื้อยศ", style=disnake.ButtonStyle.green, custom_id=f"confirm_buyrole_{r_id}")
        btn_cancel = disnake.ui.Button(label="ยกเลิกการซื้อยศ", style=disnake.ButtonStyle.red, custom_id="cancel_buy_process")
        await inter.response.send_message(embed=embed, components=[btn_confirm, btn_cancel], ephemeral=True)

# --- AI MESSAGE SYSTEM (ระบบ AI ถูกอัปเดตโครงสร้างการตอบกลับให้รองรับไลบรารี google-genai ตัวใหม่ล่าสุดเรียบร้อย) ---
@bot.event
async def on_message(message: disnake.Message):
    if message.channel.id != TARGET_CHANNEL_ID or message.author == bot.user:
        return

    try:
        async with message.channel.typing():
            # โค้ดใหม่ ทำงานคู่ขนาน บอทไม่ค้างแน่นอน
            response = await client.aio.models.generate_content(
                model="gemini-2.5-flash",
                contents=message.content,
                config={
                    "system_instruction": system_prompt,
                    "temperature": generation_config["temperature"],
                    "top_p": generation_config["top_p"],
                    "top_k": generation_config["top_k"],
                    "max_output_tokens": generation_config["max_output_tokens"]
                }
            )
            reply_text = response.text
            
            if len(reply_text) > 1900:
                import io
                file_content = io.BytesIO(reply_text.encode('utf-8'))
                discord_file = disnake.File(fp=file_content, filename="response_code.txt")
                await message.reply("เนื้อหามีความยาวเกินกำหนด ระบบได้จัดส่งไฟล์คำตอบให้คุณแล้ว:", file=discord_file)
            else:
                await message.reply(reply_text)
                
    except Exception as e:
        error_msg = str(e).lower()
        if any(x in error_msg for x in ["quota", "403", "429", "api_key", "invalid"]):
            print(f"[*] เกิดข้อผิดพลาดกับ API - {e}")
            print("[*] กำลังสลับ API Key ไปยังคีย์ถัดไป...")
            global current_key_index
            current_key_index += 1
            if setup_gemini():
                await message.reply("🔄 ระบบทำการสลับ API Key ให้ใหม่เนื่องจากคีย์เดิมเกิดข้อผิดพลาด กรุณาส่งข้อความอีกครั้งครับ")
            else:
                await message.reply("❌ API Key ทั้งหมดในระบบไม่สามารถใช้งานได้ กรุณาตรวจสอบคีย์ของคุณ")
        else:
            await message.reply(f"เกิดข้อผิดพลาดในระบบ: {e}")

# ================= 💾 COMMANDS SECTION =================

@bot.slash_command(name="order-system", description="NOFACE X - ส่งแผงควบคุมระบบตรวจสอบประวัติการสั่งซื้อซัพพอร์ตลูกค้า", default_member_permissions=disnake.Permissions(administrator=True))
@commands.has_permissions(administrator=True)
async def order_system(inter: disnake.ApplicationCommandInteraction):
    await inter.response.defer()
    embed = disnake.Embed(title=" ระบบซัพพอร์ต ดูแลลูกค้า NOFACE X", description="ระบบจัดการและบริการลูกค้า", color=disnake.Color.dark_red())
    embed.set_image(url=SUPPORT_IMAGE_URL)
    btn_check_orders = disnake.ui.Button(label="เช็คสถานะออเดอร์", style=disnake.ButtonStyle.blurple, custom_id="btn_check_orders", emoji="🔍")
    await inter.edit_original_message(embed=embed, components=[btn_check_orders])

@bot.slash_command(name="product-add", description="เพิ่มสินค้าชิ้นใหม่เข้าหน้าร้านพร้อมกำหนดสต็อก", default_member_permissions=disnake.Permissions(administrator=True))
@commands.has_permissions(administrator=True)
async def add_product(inter: disnake.ApplicationCommandInteraction, name: str, price: float, link: str, category: str, stock: int):
    await inter.response.defer(ephemeral=True)
    global shop_db
    shop_db = load_shop()
    cat_id = next((k for k, v in shop_db["categories"].items() if v == category), None)
    if not cat_id:
        await inter.edit_original_message(content="❌ ไม่พบชื่อหมวดหมู่สินค้านี้ในระบบ")
        return
    p_id = str(len(shop_db["products"]) + 1)
    shop_db["products"][p_id] = {"name": name, "price": price, "link": link, "category": cat_id, "stock": max(0, stock)}
    save_shop(shop_db)
    await inter.edit_original_message(content=f"✅ เพิ่มสินค้า **{name}** ราคา {price} บาท [สต็อกคงเหลือ: {stock} ชิ้น] เรียบร้อย!")

@bot.slash_command(name="stock-manage", description="ระบบจัดการสต็อกสินค้า - เพิ่มจำนวนหรือลดจำนวนสต็อก", default_member_permissions=disnake.Permissions(administrator=True))
@commands.has_permissions(administrator=True)
async def manage_stock(inter: disnake.ApplicationCommandInteraction, product_name: str, quantity: int):
    await inter.response.defer(ephemeral=True)
    global shop_db
    shop_db = load_shop()
    target_id = next((k for k, v in shop_db["products"].items() if v["name"] == product_name), None)
    if not target_id:
        await inter.edit_original_message(content="❌ ไม่พบสินค้าชื่อนี้ในระบบ")
        return
    shop_db["products"][target_id]["stock"] = max(0, shop_db["products"][target_id].get("stock", 0) + quantity)
    save_shop(shop_db)
    await inter.edit_original_message(content=f"📦 อัปเดตสต็อกสินค้า **{product_name}** แล้ว! (ยอดสต็อกปัจจุบัน: {shop_db['products'][target_id]['stock']} ชิ้น)")

@bot.slash_command(name="check-data", description="เช็คข้อมูลทั้งหมดในระบบบอท", default_member_permissions=disnake.Permissions(administrator=True))
@commands.has_permissions(administrator=True)
async def check_data_all(inter: disnake.ApplicationCommandInteraction):
    await inter.response.defer(ephemeral=True)
    global shop_db
    shop_db = load_shop()
    embed = disnake.Embed(title="📊 ข้อมูลระบบจัดการร้านค้ารวมทั้งหมด", color=disnake.Color.purple())
    prod_desc = ""
    if shop_db.get("products"):
        for p_id, p in shop_db["products"].items():
            prod_desc += f"🔹 **ID:** `{p_id}` | **ชื่อ:** {p['name']}\n💵 **ราคา:** {p['price']} บาท | 📦 **คงเหลือ:** {p.get('stock', 0)} ชิ้น\n\n"
    else: prod_desc = "ยังไม่มีสินค้าในระบบ"
    embed.add_field(name="🛒 รายการสินค้าและสต็อกทั้งหมด", value=prod_desc, inline=False)
    
    role_desc = ""
    if shop_db.get("roles"):
        for r_id, r in shop_db["roles"].items():
            role_desc += f"👑 **ID ยศ:** `{r_id}` | **เมนู:** {r['name']}\n💰 **ราคา:** {r['price']} บาท | 🆔 **Role ID:** `{r['role_id']}`\n\n"
    else: role_desc = "ยังไม่มีการตั้งค่ายศขายในระบบ"
    embed.add_field(name="👑 รายการระบบขายยศ VIP ทั้งหมด", value=role_desc, inline=False)
    await inter.edit_original_message(embed=embed)

@bot.slash_command(name="shop", description="หน้าร้านค้าหลัก", default_member_permissions=disnake.Permissions(administrator=True))
@commands.has_permissions(administrator=True)
async def shop_front(inter: disnake.ApplicationCommandInteraction):
    await inter.response.defer()
    embed = disnake.Embed(title="🛒 ยินดีต้อนรับสู่ร้านค้า", description="เลือกซื้อสินค้า หรือ ซื้อยศวีไอพี จากเมนูด้านล่าง", color=disnake.Color.purple())
    embed.set_image(url=SHOP_IMAGE_URL)
    await inter.edit_original_message(embed=embed, components=create_shop_components())

@bot.slash_command(name="category-add", description="เพิ่มหมวดหมู่สินค้าใหม่", default_member_permissions=disnake.Permissions(administrator=True))
@commands.has_permissions(administrator=True)
async def add_category(inter: disnake.ApplicationCommandInteraction, name: str):
    await inter.response.defer(ephemeral=True)
    global shop_db
    shop_db = load_shop()
    cat_id = str(len(shop_db["categories"]) + 1)
    shop_db["categories"][cat_id] = name
    save_shop(shop_db)
    await inter.edit_original_message(content=f"✅ เพิ่มหมวดหมู่สินค้า **{name}** เรียบร้อยแล้ว!")

@bot.slash_command(name="money-add", description="เพิ่มเงินคงเหลือให้สมาชิก", default_member_permissions=disnake.Permissions(administrator=True))
@commands.has_permissions(administrator=True)
async def add_balance(inter: disnake.ApplicationCommandInteraction, member: disnake.Member, amount: float):
    await inter.response.defer(ephemeral=True)
    global user_db
    user_db = load_users()
    u_id = str(member.id)
    u_data = get_user_data(u_id)
    u_data["balance"] += amount
    save_users(user_db)
    await inter.edit_original_message(content=f"✅ เพิ่มเงินให้ {member.mention} จำนวน **{amount}** บาท สำเร็จ!")

@bot.slash_command(name="role-catadd", description="เพิ่มหมวดหมู่ของระบบขายยศ VIP", default_member_permissions=disnake.Permissions(administrator=True))
@commands.has_permissions(administrator=True)
async def add_role_category(inter: disnake.ApplicationCommandInteraction, name: str):
    await inter.response.defer(ephemeral=True)
    global shop_db
    shop_db = load_shop()
    rcat_id = str(len(shop_db["role_categories"]) + 1)
    shop_db["role_categories"][rcat_id] = name
    save_shop(shop_db)
    await inter.edit_original_message(content=f"✅ เพิ่มหมวดหมู่ยศ **{name}** เรียบร้อยแล้ว!")

@bot.slash_command(name="role-add", description="เพิ่มไอเทมยศ VIP เพื่อวางขาย", default_member_permissions=disnake.Permissions(administrator=True))
@commands.has_permissions(administrator=True)
async def add_role_item(inter: disnake.ApplicationCommandInteraction, name: str, price: float, role_id: str, category: str):
    await inter.response.defer(ephemeral=True)
    global shop_db
    shop_db = load_shop()
    rcat_id = next((k for k, v in shop_db["role_categories"].items() if v == category), None)
    if not rcat_id:
        await inter.edit_original_message(content="❌ ไม่พบหมวดหมู่ยศนี้ในระบบ")
        return
    r_id = str(len(shop_db["roles"]) + 1)
    shop_db["roles"][r_id] = {"name": name, "price": price, "role_id": role_id, "category": rcat_id}
    save_shop(shop_db)
    await inter.edit_original_message(content=f"✅ เพิ่มระบบขายยศ **{name}** เข้าหมวดหมู่เรียบร้อย!")

# ====================================================================
# 🆕 ส่วนที่เพิ่มเข้ามาใหม่: ระบบลบข้อมูล & ประกาศแจ้งเตือนเติมสต็อกผ่าน Webhook สีสัน
# ====================================================================

@bot.slash_command(name="category-delete", description="ลบหมวดหมู่สินค้าที่ไม่ต้องการออกจากระบบ", default_member_permissions=disnake.Permissions(administrator=True))
@commands.has_permissions(administrator=True)
async def delete_category(inter: disnake.ApplicationCommandInteraction, category_name: str):
    await inter.response.defer(ephemeral=True)
    global shop_db
    shop_db = load_shop()
    
    cat_id = next((k for k, v in shop_db["categories"].items() if v == category_name), None)
    if not cat_id:
        await inter.edit_original_message(content=f"❌ ไม่พบหมวดหมู่สินค้าชื่อ **{category_name}** ในระบบ")
        return
        
    del shop_db["categories"][cat_id]
    prods_to_del = [k for k, v in shop_db["products"].items() if v.get("category") == cat_id]
    for p_id in prods_to_del:
        del shop_db["products"][p_id]
        
    save_shop(shop_db)
    await inter.edit_original_message(content=f"🗑️ ลบหมวดหมู่สินค้า **{category_name}** ออกเรียบร้อยครับ!")

@bot.slash_command(name="role-catdelete", description="ลบหมวดหมู่ของระบบขายยศ VIP ออกจากระบบ", default_member_permissions=disnake.Permissions(administrator=True))
@commands.has_permissions(administrator=True)
async def delete_role_category(inter: disnake.ApplicationCommandInteraction, category_name: str):
    await inter.response.defer(ephemeral=True)
    global shop_db
    shop_db = load_shop()
    
    rcat_id = next((k for k, v in shop_db["role_categories"].items() if v == category_name), None)
    if not rcat_id:
        await inter.edit_original_message(content=f"❌ ไม่พบหมวดหมู่ยศชื่อ **{category_name}** ในระบบ")
        return
        
    del shop_db["role_categories"][rcat_id]
    roles_to_del = [k for k, v in shop_db["roles"].items() if v.get("category") == rcat_id]
    for r_id in roles_to_del:
        del shop_db["roles"][r_id]
        
    save_shop(shop_db)
    await inter.edit_original_message(content=f"🗑️ ลบหมวดหมู่ยศ **{category_name}** ออกเรียบร้อยครับ!")

@bot.slash_command(name="product-delete", description="ลบสินค้าออกจากระบบหน้าร้านค้ารวม", default_member_permissions=disnake.Permissions(administrator=True))
@commands.has_permissions(administrator=True)
async def delete_product(inter: disnake.ApplicationCommandInteraction, product_name: str):
    await inter.response.defer(ephemeral=True)
    global shop_db
    shop_db = load_shop()
    
    p_id = next((k for k, v in shop_db["products"].items() if v["name"] == product_name), None)
    if not p_id:
        await inter.edit_original_message(content=f"❌ ไม่พบสินค้าชื่อ **{product_name}** ในระบบ")
        return
        
    del shop_db["products"][p_id]
    save_shop(shop_db)
    await inter.edit_original_message(content=f"🗑️ ลบสินค้าชื่อ **{product_name}** เรียบร้อยแล้ว!")

@bot.slash_command(name="role-delete", description="ลบไอเทมยศ VIP ออกจากการวางขายหน้าร้าน", default_member_permissions=disnake.Permissions(administrator=True))
@commands.has_permissions(administrator=True)
async def delete_role_item(inter: disnake.ApplicationCommandInteraction, role_item_name: str):
    await inter.response.defer(ephemeral=True)
    global shop_db
    shop_db = load_shop()
    
    r_id = next((k for k, v in shop_db["roles"].items() if v["name"] == role_item_name), None)
    if not r_id:
        await inter.edit_original_message(content=f"❌ ไม่พบไอเทมยศชื่อ **{role_item_name}** ในระบบ")
        return
        
    del shop_db["roles"][r_id]
    save_shop(shop_db)
    await inter.edit_original_message(content=f"🗑️ ลบไอเทมยศชื่อ **{role_item_name}** เรียบร้อยแล้ว!")

@bot.slash_command(name="product-add-alert", description="เพิ่มสินค้าใหม่พร้อมส่งแจ้งเตือนเติมสต็อกข้อความสีผ่านเว็บฮุกชื่อ NOFACE X", default_member_permissions=disnake.Permissions(administrator=True))
@commands.has_permissions(administrator=True)
async def add_product_with_alert(inter: disnake.ApplicationCommandInteraction, name: str, price: float, link: str, category: str, stock: int):
    await inter.response.defer(ephemeral=True)
    global shop_db
    shop_db = load_shop()
    
    cat_id = next((k for k, v in shop_db["categories"].items() if v == category), None)
    if not cat_id:
        await inter.edit_original_message(content="❌ ไม่พบชื่อหมวดหมู่สินค้านี้ในระบบ")
        return
        
    p_id = str(len(shop_db["products"]) + 1)
    shop_db["products"][p_id] = {"name": name, "price": price, "link": link, "category": cat_id, "stock": max(0, stock)}
    save_shop(shop_db)
    
    await inter.edit_original_message(content=f"✅ เพิ่มสินค้า **{name}** และส่งข้อความประกาศเรียบร้อยแล้ว!")
    
    # ดึงข้อมูลแชนเนลสำหรับส่งข้อความแจ้งเตือนแจ้งเติมสต็อก
    alert_channel = bot.get_channel(LOG_STOCK_ALERT_CHANNEL_ID)
    if alert_channel:
        try:
            # ค้นหา Webhook ที่ชื่อเดียวกับระบบเพื่อไม่ให้สร้างซ้ำซ้อน
            webhooks = await alert_channel.webhooks()
            webhook = next((w for w in webhooks if w.name == "NOFACE X Webhook"), None)
            if not webhook:
                webhook = await alert_channel.create_webhook(name="NOFACE X Webhook")
                
            # สร้างกล่องข้อความสี (Embed) เพื่อแสดงข้อมูลการเติมสินค้าให้สวยงามและเป็นระเบียบ
            embed = disnake.Embed(
                title="📥 แจ้งเติมสต็อคสินค้า",
                description="ขณะนี้สินค้าได้รับการอัปเดตสต็อกเข้าสู่ระบบร้านค้าเรียบร้อยแล้วน้า!",
                color=0xff0055,  # โค้ดสีแดงสด/ชมพูสะท้อนแสงสไตล์ Dark Cyberpunk
                timestamp=datetime.now()
            )
            embed.add_field(name="📦 ชื่อสินค้า", value=f"**{name}**", inline=False)
            embed.add_field(name="💵 ราคาขาย", value=f"`{price}` บาท", inline=True)
            embed.add_field(name="📊 สต็อกที่เติมเข้ามา", value=f"`{stock}` ชิ้น", inline=True)
            embed.add_field(name="📁 หมวดหมู่สินค้า", value=f"{category}", inline=False)
            embed.set_image(url=SHOP_IMAGE_URL)
            embed.set_footer(text="NOFACE X SHOP SYSTEM")
            
            # ส่งประกาศโดยปลอมแปลงข้อมูลบอทเป็น NOFACE X และดึงรูปโปรไฟล์ของร้านค้าโดยใช้ Webhook
            await webhook.send(
                content="@everyone **📢 แจ้งเติมสต็อคสินค้าใหม่เข้ามาแล้วจ้า !**",
                embed=embed,
                username="NOFACE X",
                avatar_url=SHOP_IMAGE_URL
            )
        except Exception as e:
            print(f"[-] ไม่สามารถส่งข้อความผ่าน Webhook ได้เนื่องจาก: {e}")

# ====================================================================

@bot.event
async def on_slash_command_error(inter: disnake.ApplicationCommandInteraction, error):
    if isinstance(error, commands.MissingPermissions):
        if inter.response.is_done():
            await inter.edit_original_message(content="❌ เฉพาะแอดมินเท่านั้นที่มีสิทธิ์ใช้งานคำสั่งนี้!")
        else:
            await inter.response.send_message("❌ เฉพาะแอดมินเท่านั้นที่มีสิทธิ์ใช้งานคำสั่งนี้!", ephemeral=True)
    else:
        raise error

bot.run(TOKEN)