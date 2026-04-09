import streamlit as st
import sqlite3
import datetime
import requests
import base64
from PIL import Image
import io
import os
import hashlib
import pandas as pd

# ===================== 配置 =====================
BAIDU_API_KEY = "your-api"
BAIDU_SECRET_KEY = "your-secret"

# ===================== 工具函数 =====================
def hash_password(pwd):
    return hashlib.md5(pwd.encode()).hexdigest()

def img_to_blob(img):
    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=85)
    return buf.getvalue()

def blob_to_img(blob):
    return Image.open(io.BytesIO(blob))

# ===================== 百度AI识别 =====================
def get_baidu_token():
    url = "https://aip.baidubce.com/oauth/2.0/token"
    params = {
        "grant_type": "client_credentials",
        "client_id": BAIDU_API_KEY,
        "client_secret": BAIDU_SECRET_KEY
    }
    try:
        r = requests.post(url, params=params, timeout=8)
        return r.json().get("access_token")
    except Exception as e:
        print(f"获取token失败: {e}")
        return None

def ai_recognize(img_file):
    if not BAIDU_API_KEY or not BAIDU_SECRET_KEY:
        return "未配置API_KEY"

    token = get_baidu_token()
    if not token:
        return "获取AI令牌失败"

    try:
        img = Image.open(img_file)
        buf = io.BytesIO()
        img.save(buf, format='JPEG')
        b64 = base64.b64encode(buf.getvalue()).decode()

        url = f"https://aip.baidubce.com/rest/2.0/image-classify/v2/advanced_general?access_token={token}"
        r = requests.post(url, data={"image": b64, "top_num": 3}, timeout=10)
        res = r.json()
        return "、".join([x["keyword"] for x in res.get("result", [])]) if res.get("result") else "未识别"
    except Exception as e:
        print(f"识别失败: {e}")
        return "识别失败"

# ===================== 数据库 =====================
def init_db():
    conn = sqlite3.connect("lost_found.db")
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS items
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  type TEXT, name TEXT, category TEXT,
                  time TEXT, location TEXT, description TEXT,
                  image BLOB, ai_result TEXT,
                  publisher TEXT, contact TEXT, create_time TEXT,
                  status INTEGER DEFAULT 0, 
                  is_hidden INTEGER DEFAULT 0)''')
    
    try:
        c.execute("SELECT status FROM items LIMIT 1")
    except sqlite3.OperationalError:
        c.execute("ALTER TABLE items ADD COLUMN status INTEGER DEFAULT 0")
        c.execute("ALTER TABLE items ADD COLUMN is_hidden INTEGER DEFAULT 0")

    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (username TEXT PRIMARY KEY, password TEXT, role TEXT DEFAULT 'user')''')

    c.execute('''CREATE TABLE IF NOT EXISTS chat_messages
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  item_id INTEGER,
                  sender TEXT,
                  receiver TEXT,
                  message TEXT,
                  create_time TEXT)''')

    c.execute("SELECT * FROM users WHERE username='admin'")
    if not c.fetchone():
        c.execute("INSERT INTO users VALUES ('admin', ?, 'admin')", (hash_password("admin123"),))
    else:
        c.execute("UPDATE users SET role='admin' WHERE username='admin'")

    conn.commit()
    conn.close()

# ===================== 搜索功能 =====================
def search_items(keyword, category, item_type):
    conn = sqlite3.connect("lost_found.db")
    c = conn.cursor()
    query = "SELECT * FROM items WHERE is_hidden=0"
    params = []

    if keyword:
        query += " AND (name LIKE ? OR description LIKE ?)"
        params.extend([f"%{keyword}%", f"%{keyword}%"])
    if category and category != "全部":
        query += " AND category = ?"
        params.append(category)
    if item_type != "全部":
        t = "lost" if item_type == "丢失" else "found"
        query += " AND type = ?"
        params.append(t)

    query += " ORDER BY create_time DESC"
    c.execute(query, params)
    items = c.fetchall()
    conn.close()
    return items

# ===================== 美化界面 =====================
def set_style():
    st.set_page_config(page_title="🎓 校园失物招领", page_icon="🎓", layout="wide")
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;500;700&display=swap');
    html, body, * { font-family: 'Noto Sans SC', sans-serif; }
    .main { background: linear-gradient(to right, #f7fafc, #edf2f7); }
    .stButton>button {
        background: linear-gradient(90deg, #4285F4, #3367D6);
        color: white; border-radius: 10px; padding: 10px 22px; font-size:15px; border:0;
    }
    .stTextInput>div>div, .stSelectbox>div>div, .stDateInput>div>div { border-radius:10px; }
    .stExpander { border-radius:12px; background:white; box-shadow:0 2px 8px rgba(0,0,0,0.05); margin-bottom:10px; }
    .search-box { background:white; padding:20px; border-radius:15px; box-shadow:0 2px 10px rgba(0,0,0,0.05); margin-bottom:20px; }
    h1 { font-weight:700; color:#1e3a8a; }
    h2 { font-weight:500; color:#2c5282; }
    </style>
    """, unsafe_allow_html=True)

# ===================== 登录 =====================
def login_page():
    st.title("🎓 校园失物招领智能平台")
    st.subheader("🔐 安全登录 / 注册")
    tab1, tab2 = st.tabs(["登录", "注册"])
    with tab1:
        user = st.text_input("用户名", key="login_user")
        pwd = st.text_input("密码", type="password", key="login_pwd")
        if st.button("登录", key="login_btn"):
            conn = sqlite3.connect("lost_found.db")
            c = conn.cursor()
            c.execute("SELECT password, role FROM users WHERE username=?", (user,))
            res = c.fetchone()
            conn.close()
            if res and res[0] == hash_password(pwd):
                st.session_state["user"] = user
                st.session_state["role"] = res[1]
                st.success("登录成功！")
                st.rerun()
            else:
                st.error("用户名或密码错误")
    with tab2:
        new_user = st.text_input("用户名", key="reg_user")
        new_pwd = st.text_input("密码", type="password", key="reg_pwd")
        confirm = st.text_input("确认密码", type="password", key="reg_confirm")
        if st.button("注册", key="reg_btn"):
            if new_pwd != confirm:
                st.warning("两次密码不一致")
                return
            conn = sqlite3.connect("lost_found.db")
            c = conn.cursor()
            c.execute("SELECT * FROM users WHERE username=?", (new_user,))
            if c.fetchone():
                st.error("用户名已存在")
            else:
                c.execute("INSERT INTO users VALUES (?, ?, 'user')", (new_user, hash_password(new_pwd)))
                conn.commit()
                st.success("注册成功！")
            conn.close()

# ===================== 主界面 =====================
def main_page():
    if "user" not in st.session_state or "role" not in st.session_state:
        login_page()
        return

    user = st.session_state["user"]
    role = st.session_state["role"]

    menu = ["🏠 首页", "🔴 我丢了东西", "🟢 我捡到东西", "🤖 AI匹配", "📋 我的发布", "💬 我的私聊"]
    if role == "admin":
        menu.append("🔐 管理面板")
        menu.append("📊 一键导入数据")

    choice = st.sidebar.selectbox("菜单导航", menu)
    st.sidebar.write(f"👤 当前用户：{user}")
    if st.sidebar.button("🚪 退出登录"):
        st.session_state.clear()
        st.rerun()

    conn = sqlite3.connect("lost_found.db")
    c = conn.cursor()

    # ----------------------
    # 1. 首页
    # ----------------------
    if choice == "🏠 首页":
        st.title("🏠 校园失物招领平台")
        st.markdown("<div class='search-box'>", unsafe_allow_html=True)
        st.subheader("🔍 全局搜索")
        col1, col2, col3 = st.columns(3)
        with col1:
            keyword = st.text_input("关键词（名称/描述）", key="search_keyword")
        with col2:
            category = st.selectbox("物品类别", ["全部", "校园卡", "耳机", "钥匙", "手机", "证件", "其他"], key="search_category")
        with col3:
            t = st.selectbox("类型", ["全部", "丢失", "捡到"], key="search_type")
        st.markdown("</div>", unsafe_allow_html=True)

        items = search_items(keyword, category, t)
        st.success(f"共找到 {len(items)} 条结果")

        colA, colB = st.columns(2)
        for i, item in enumerate(items):
            col = colA if i%2==0 else colB
            with col:
                t_str = "🔴 丢失" if item[1]=="lost" else "🟢 捡到"
                with st.expander(f"{t_str} | {item[2]}"):
                    st.write(f"**名称**：{item[2]}")
                    st.write(f"**类别**：{item[3]}")
                    st.write(f"**时间**：{item[4]}")
                    st.write(f"**地点**：{item[5]}")
                    st.write(f"**描述**：{item[6]}")
                    st.write(f"**AI识别**：{item[8]}")
                    st.write(f"**联系人**：{item[10]}")
                    if item[7]:
                        st.image(blob_to_img(item[7]), width=250)
                    
                    if item[9] != user:
                        if st.button(f"💬 联系发布者 ({item[9]})", key=f"contact_{item[0]}"):
                            st.session_state["chat_with"] = {
                                "item_id": item[0],
                                "target_user": item[9],
                                "item_name": item[2]
                            }
                            st.success(f"已准备与 {item[9]} 聊天，请点击左侧菜单【💬 我的私聊】")
                            st.rerun()
                    else:
                        st.info("这是你发布的物品")

    # ----------------------
    # 2. 发布丢失（全部选填）
    # ----------------------
    elif choice == "🔴 我丢了东西":
        st.title("🔴 发布丢失物品")
        with st.form("lost"):
            name = st.text_input("物品名称（选填）", key="lost_name")
            cate = st.selectbox("类别（选填）", ["全部", "校园卡","耳机","钥匙","手机","证件","其他"], key="lost_cate")
            time = st.date_input("丢失时间（选填）", key="lost_time")
            loc = st.text_input("丢失地点（选填）", key="lost_loc")
            desc = st.text_area("物品描述（选填）", key="lost_desc")
            contact = st.text_input("联系方式（选填）", key="lost_contact")
            img = st.file_uploader("上传图片（选填）", type=["jpg","png"], key="lost_img")
            if st.form_submit_button("✅ 发布丢失信息"):
                ai = ai_recognize(img) if img else "未上传"
                img_blob = img_to_blob(Image.open(img)) if img else None
                c.execute('''INSERT INTO items VALUES (NULL,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                          ("lost", name, cate, str(time), loc, desc, img_blob, ai, user, contact, str(datetime.datetime.now()), 0, 0))
                conn.commit()
                st.success("发布成功！")

    # ----------------------
    # 3. 发布捡到（全部选填）
    # ----------------------
    elif choice == "🟢 我捡到东西":
        st.title("🟢 发布捡到物品")
        with st.form("found"):
            name = st.text_input("物品名称（选填）", key="found_name")
            cate = st.selectbox("类别（选填）", ["全部", "校园卡","耳机","钥匙","手机","证件","其他"], key="found_cate")
            time = st.date_input("捡到时间（选填）", key="found_time")
            loc = st.text_input("捡到地点（选填）", key="found_loc")
            desc = st.text_area("物品描述（选填）", key="found_desc")
            contact = st.text_input("联系方式（选填）", key="found_contact")
            img = st.file_uploader("上传图片（选填）", type=["jpg","png"], key="found_img")
            if st.form_submit_button("✅ 发布捡到信息"):
                ai = ai_recognize(img) if img else "未上传"
                img_blob = img_to_blob(Image.open(img)) if img else None
                c.execute('''INSERT INTO items VALUES (NULL,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                          ("found", name, cate, str(time), loc, desc, img_blob, ai, user, contact, str(datetime.datetime.now()), 0, 0))
                conn.commit()
                st.success("发布成功！")

    # ----------------------
    # 4. AI智能匹配
    # ----------------------
    elif choice == "🤖 AI匹配":
        st.title("🤖 AI智能匹配 / 失物找回系统")
        st.info("💡 匹配规则：严格区分「丢失/捡到」类型，仅匹配物品名称完全一致的物品")
        
        c.execute('SELECT * FROM items WHERE publisher = ?', (user,))
        user_items = c.fetchall()
        
        if not user_items:
            st.info("👋 你还没有发布任何物品，无法进行匹配")
        else:
            for item in user_items:
                item_id, item_type, name, category, time, loc, desc, img_blob, ai_res, _, contact, _, item_status, is_hidden = item
                
                if is_hidden and item_status == 0:
                     continue

                opposite_type = "lost" if item_type == "found" else "found"
                
                c.execute('''
                    SELECT * FROM items 
                    WHERE type = ? 
                      AND name = ? 
                      AND id != ?
                    ORDER BY create_time DESC
                ''', (opposite_type, name, item_id))
                matches = c.fetchall()
                
                status_icon = "🤝" if item_status == 1 else ("🔴" if item_type=="lost" else "🟢")
                status_text = "已配对" if item_status == 1 else ("丢失" if item_type=="lost" else "捡到")
                
                with st.expander(f"{status_icon} 匹配：{name} | 我的状态：{status_text}"):
                    if item_status == 1:
                        st.success("🎉 恭喜！您已将此物品标记为【已配对/已解决】")
                    
                    if matches:
                        active_matches = [m for m in matches if m[12] == 0]
                        solved_matches = [m for m in matches if m[12] == 1]
                        
                        if active_matches:
                            st.warning(f"⚠️ 找到 {len(active_matches)} 条潜在匹配（对方仍在寻找）")
                            for match in active_matches:
                                m_id, m_type, m_name, m_category, m_time, m_loc, m_desc, m_img, m_ai, m_pub, m_contact, m_create, m_status, m_hidden = match
                                
                                st.write(f"**物品名称**：{m_name}")
                                st.write(f"**类别**：{m_category}")
                                st.write(f"**时间**：{m_time}")
                                st.write(f"**地点**：{m_loc}")
                                st.write(f"**描述**：{m_desc}")
                                st.write(f"**联系人**：{m_contact}")
                                if m_img:
                                    try:
                                        st.image(blob_to_img(m_img), width=250)
                                    except Exception as e:
                                        st.error("图片加载失败")
                                
                                if st.button(f"💬 联系 {m_pub}", key=f"match_contact_{item_id}_{m_id}"):
                                    st.session_state["chat_with"] = {
                                        "item_id": m_id,
                                        "target_user": m_pub,
                                        "item_name": m_name
                                    }
                                    st.rerun()
                                st.divider()
                        
                        if solved_matches:
                            st.info(f"ℹ️ 另有 {len(solved_matches)} 条匹配已显示【已配对】（对方可能已找到）")

                    else:
                        st.info("ℹ️ 暂无精准匹配，继续留意平台动态")

    # ----------------------
    # 5. 我的发布
    # ----------------------
    elif choice == "📋 我的发布":
        st.title("📋 我发布的物品管理")
        
        tab_active, tab_history = st.tabs(["🟢 进行中/活跃", "📂 历史记录/隐藏"])
        
        with tab_active:
            c.execute('SELECT * FROM items WHERE publisher=? AND is_hidden=0 ORDER BY create_time DESC', (user,))
            active_items = c.fetchall()
            
            if not active_items:
                st.info("暂无进行中的发布物品")
            
            for item in active_items:
                item_id = item[0]
                t = "丢失" if item[1]=="lost" else "捡到"
                status_text = "🤝 已配对" if item[12] == 1 else "🔍 寻找中"
                
                with st.expander(f"{t}：{item[2]} | 状态：{status_text}"):
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        st.write(f"**时间**：{item[4]} | **地点**：{item[5]}")
                        st.write(f"**描述**：{item[6]}")
                        if item[7]:
                            try:
                                st.image(blob_to_img(item[7]), width=150)
                            except:
                                pass
                    
                    with col2:
                        st.caption("操作面板")
                        if item[12] == 0:
                            if st.button("✅ 标记为已解决", key=f"done_{item_id}"):
                                c.execute("UPDATE items SET status=1 WHERE id=?", (item_id,))
                                conn.commit()
                                st.rerun()
                        
                        if st.button("✏️ 编辑信息", key=f"edit_{item_id}"):
                            st.session_state[f"edit_item_{item_id}"] = True
                        
                        if st.button("📥 隐藏/归档", key=f"hide_{item_id}"):
                            c.execute("UPDATE items SET is_hidden=1 WHERE id=?", (item_id,))
                            conn.commit()
                            st.rerun()
                            
                        if st.button("🗑️ 永久删除", key=f"del_{item_id}"):
                            c.execute("DELETE FROM items WHERE id=?", (item_id,))
                            c.execute("DELETE FROM chat_messages WHERE item_id=?", (item_id,))
                            conn.commit()
                            st.rerun()

                    if st.session_state.get(f"edit_item_{item_id}", False):
                        st.markdown("---")
                        st.subheader(f"编辑：{item[2]}")
                        with st.form(key=f"form_edit_{item_id}"):
                            e_name = st.text_input("物品名称", value=item[2], key=f"e_name_{item_id}")
                            e_cate = st.selectbox("类别", ["校园卡","耳机","钥匙","手机","证件","其他"], index=["校园卡","耳机","钥匙","手机","证件","其他"].index(item[3]) if item[3] in ["校园卡","耳机","钥匙","手机","证件","其他"] else 5, key=f"e_cate_{item_id}")
                            e_time = st.text_input("时间", value=item[4], key=f"e_time_{item_id}")
                            e_loc = st.text_input("地点", value=item[5], key=f"e_loc_{item_id}")
                            e_desc = st.text_area("描述", value=item[6], key=f"e_desc_{item_id}")
                            e_contact = st.text_input("联系方式", value=item[10], key=f"e_contact_{item_id}")
                            
                            col_btn1, col_btn2 = st.columns(2)
                            with col_btn1:
                                if st.form_submit_button("💾 保存修改"):
                                    c.execute('''UPDATE items SET name=?, category=?, time=?, location=?, description=?, contact=? WHERE id=?''',
                                              (e_name, e_cate, e_time, e_loc, e_desc, e_contact, item_id))
                                    conn.commit()
                                    st.session_state[f"edit_item_{item_id}"] = False
                                    st.success("修改成功！")
                                    st.rerun()
                            with col_btn2:
                                if st.form_submit_button("❌ 取消"):
                                    st.session_state[f"edit_item_{item_id}"] = False
                                    st.rerun()

        with tab_history:
            c.execute('SELECT * FROM items WHERE publisher=? AND (is_hidden=1 OR status=1) ORDER BY create_time DESC', (user,))
            history_items = c.fetchall()
            
            if not history_items:
                st.info("暂无历史记录")
            
            for item in history_items:
                item_id = item[0]
                t = "丢失" if item[1]=="lost" else "捡到"
                status_tag = "📥 已隐藏" if item[13]==1 else "🤝 已完成"
                
                with st.expander(f"{t}：{item[2]} | {status_tag}"):
                    st.write(f"**时间**：{item[4]} | **地点**：{item[5]}")
                    st.write(f"**描述**：{item[6]}")
                    
                    if item[13] == 1:
                        if st.button("📤 恢复显示", key=f"restore_{item_id}"):
                            c.execute("UPDATE items SET is_hidden=0 WHERE id=?", (item_id,))
                            conn.commit()
                            st.rerun()
                    
                    if item[12] == 1:
                        if st.button("🔄 重新开启寻找", key=f"reopen_{item_id}"):
                            c.execute("UPDATE items SET status=0 WHERE id=?", (item_id,))
                            conn.commit()
                            st.rerun()
                            
                    if st.button("🗑️ 永久删除", key=f"del_hist_{item_id}"):
                        c.execute("DELETE FROM items WHERE id=?", (item_id,))
                        c.execute("DELETE FROM chat_messages WHERE item_id=?", (item_id,))
                        conn.commit()
                        st.rerun()

    # ----------------------
    # 6. 我的私聊
    # ----------------------
    elif choice == "💬 我的私聊":
        st.title("💬 站内私密聊天")
        
        if "chat_with" not in st.session_state:
            st.session_state["chat_with"] = None

        if st.session_state["chat_with"]:
            chat = st.session_state["chat_with"]
            item_id = chat["item_id"]
            target = chat["target_user"]
            item_name = chat["item_name"]
            
            st.subheader(f"📦 物品：{item_name}")
            st.markdown(f"👉 正在与 **{target}** 沟通")

            with st.form("send_msg", clear_on_submit=True):
                msg = st.text_area("输入消息（仅双方可见）", key="chat_input")
                if st.form_submit_button("📤 发送"):
                    if msg.strip():
                        c.execute('INSERT INTO chat_messages VALUES (NULL,?,?,?,?,?)',
                                  (item_id, user, target, msg.strip(), str(datetime.datetime.now())))
                        conn.commit()
                        st.rerun()
                    else:
                        st.warning("消息不能为空")

            c.execute('''SELECT * FROM chat_messages
                         WHERE item_id=? AND ((sender=? AND receiver=?) OR (sender=? AND receiver=?))
                         ORDER BY create_time ASC''',
                      (item_id, user, target, target, user))
            messages = c.fetchall()
            
            c.execute("SELECT status FROM items WHERE id=?", (item_id,))
            item_status_row = c.fetchone()
            current_status = item_status_row[0] if item_status_row else 0
            
            if current_status == 1:
                st.success("🤝 该物品已标记为【配对成功/已解决】")
            
            if not messages:
                st.info("暂无聊天记录，打个招呼吧！")
            
            for m in messages:
                sender = m[2]
                content = m[4]
                if sender == user:
                    st.chat_message("user").write(f"我：{content}")
                else:
                    st.chat_message("assistant").write(f"{sender}：{content}")

            if st.button("⬅️ 返回聊天列表"):
                st.session_state["chat_with"] = None
                st.rerun()

        else:
            st.subheader("📨 我的对话")
            c.execute('''
                SELECT DISTINCT item_id,
                CASE WHEN sender=? THEN receiver ELSE sender END AS other_user
                FROM chat_messages
                WHERE sender=? OR receiver=?
            ''', (user, user, user))
            chats = c.fetchall()
            
            if not chats:
                st.info("💬 你还没有任何私信记录。可以在首页点击物品下的“联系发布者”开始聊天。")
            else:
                for item_id, other_user in chats:
                    c.execute('SELECT name FROM items WHERE id=?', (item_id,))
                    row = c.fetchone()
                    item_name = row[0] if row else "未知物品"
                    
                    if st.button(f"📦 {item_name} ↔️ {other_user}", key=f"chat_btn_{item_id}_{other_user}"):
                        st.session_state["chat_with"] = {
                            "item_id": item_id,
                            "target_user": other_user,
                            "item_name": item_name
                        }
                        st.rerun()

    # ----------------------
    # 7. 管理面板
    # ----------------------
    elif choice == "🔐 管理面板" and role == "admin":
        st.title("🔐 管理员后台")
        
        tab_items, tab_users = st.tabs(["📦 物品信息管理", "👥 用户账号管理"])
        
        with tab_items:
            st.subheader("全站物品数据审核与管理")
            c.execute("SELECT * FROM items ORDER BY create_time DESC")
            all_items = c.fetchall()
            
            st.metric("物品总数", len(all_items))
            
            if all_items:
                df_items = pd.DataFrame(all_items, columns=["ID", "类型", "名称", "类别", "时间", "地点", "描述", "图片", "AI结果", "发布者", "联系方式", "创建时间", "状态", "是否隐藏"])
                st.dataframe(df_items[["ID", "类型", "名称", "发布者", "状态", "是否隐藏"]], use_container_width=True)
                
                st.markdown("---")
                st.subheader("🛠️ 物品操作区")
                
                item_ids = [str(item[0]) for item in all_items]
                selected_id_str = st.selectbox("选择要管理的物品 ID", options=item_ids, key="admin_item_select")
                selected_id = int(selected_id_str)
                
                target_item = next((item for item in all_items if item[0] == selected_id), None)
                
                if target_item:
                    t_id, t_type, t_name, t_cate, t_time, t_loc, t_desc, t_img, t_ai, t_pub, t_contact, t_create, t_status, t_hidden = target_item
                    
                    col_info, col_act = st.columns([2, 1])
                    with col_info:
                        st.write(f"**名称**: {t_name} | **发布者**: {t_pub}")
                        st.write(f"**描述**: {t_desc}")
                        st.write(f"**当前状态**: {'🤝 已配对' if t_status==1 else '🔍 进行中'} | **可见性**: {'📥 已隐藏' if t_hidden==1 else '👁️ 公开'}")
                    
                    with col_act:
                        if st.button("🗑️ 删除该物品", key=f"admin_del_{t_id}"):
                            c.execute("DELETE FROM items WHERE id=?", (t_id,))
                            c.execute("DELETE FROM chat_messages WHERE item_id=?", (t_id,))
                            conn.commit()
                            st.success(f"物品 {t_id} 已删除")
                            st.rerun()
                        
                        new_hidden = 0 if t_hidden == 1 else 1
                        btn_text = "👁️ 设为公开" if t_hidden == 1 else "📥 设为隐藏"
                        if st.button(btn_text, key=f"admin_hide_{t_id}"):
                            c.execute("UPDATE items SET is_hidden=? WHERE id=?", (new_hidden, t_id))
                            conn.commit()
                            st.success("状态已更新")
                            st.rerun()

                    with st.expander("✏️ 编辑此物品信息"):
                        with st.form(key=f"admin_edit_form_{t_id}"):
                            ae_name = st.text_input("物品名称", value=t_name, key=f"ae_name_{t_id}")
                            ae_desc = st.text_area("描述", value=t_desc, key=f"ae_desc_{t_id}")
                            ae_contact = st.text_input("联系方式", value=t_contact, key=f"ae_contact_{t_id}")
                            ae_status = st.selectbox("状态", [0, 1], index=t_status, format_func=lambda x: "进行中" if x==0 else "已配对", key=f"ae_status_{t_id}")
                            
                            if st.form_submit_button("💾 保存修改"):
                                c.execute('''UPDATE items SET name=?, description=?, contact=?, status=? WHERE id=?''',
                                          (ae_name, ae_desc, ae_contact, ae_status, t_id))
                                conn.commit()
                                st.success("修改成功！")
                                st.rerun()

        with tab_users:
            st.subheader("注册用户管理")
            c.execute("SELECT username, role FROM users ORDER BY username")
            users = c.fetchall()
            
            if users:
                df_users = pd.DataFrame(users, columns=["用户名", "角色"])
                st.dataframe(df_users, use_container_width=True)
                
                st.markdown("---")
                st.subheader("🛠️ 用户操作区")
                
                user_names = [u[0] for u in users]
                selected_user = st.selectbox("选择要管理的用户", options=user_names, key="admin_user_select")
                
                if selected_user:
                    col_u1, col_u2 = st.columns(2)
                    with col_u1:
                        if st.button("🔑 重置密码 (默认: 123456)", key=f"reset_pwd_{selected_user}"):
                            if selected_user == "admin":
                                st.error("不能重置超级管理员密码")
                            else:
                                new_pwd_hash = hash_password("123456")
                                c.execute("UPDATE users SET password=? WHERE username=?", (new_pwd_hash, selected_user))
                                conn.commit()
                                st.success(f"用户 {selected_user} 密码已重置为 123456")
                    
                    with col_u2:
                        if st.button("🗑️ 删除用户", key=f"del_user_{selected_user}"):
                            if selected_user == "admin":
                                st.error("不能删除超级管理员")
                            else:
                                c.execute("DELETE FROM chat_messages WHERE sender=? OR receiver=?", (selected_user, selected_user))
                                c.execute("DELETE FROM items WHERE publisher=?", (selected_user,))
                                c.execute("DELETE FROM users WHERE username=?", (selected_user,))
                                conn.commit()
                                st.success(f"用户 {selected_user} 及其数据已删除")
                                st.rerun()
            else:
                st.info("暂无其他注册用户")

    # ----------------------
    # 8. 一键导入
    # ----------------------
    elif choice == "📊 一键导入数据" and role == "admin":
        st.title("📊 管理员批量导入失物数据（完美适配你的表格）")
        st.info("💡 严格按列顺序：A(0)=物品名称、B(1)=日期、C(2)=地点、D(3)=事务类型、E(4)=颜色、F(5)=联系方式、G(6)=图片")
        
        uploaded_file = st.file_uploader("📁 上传 Excel/CSV 文件", type=["xlsx", "csv"], key="import_final")
        
        if uploaded_file:
            try:
                if uploaded_file.name.endswith(".xlsx"):
                    df = pd.read_excel(uploaded_file, header=None, skiprows=2)
                else:
                    df = pd.read_csv(uploaded_file, header=None, skiprows=2)
                
                st.subheader("📄 数据预览（前10条）")
                st.dataframe(df[[0,1,2,3,4,5,6]].head(10), use_container_width=True,
                             column_config={0:"A(物品名称)",1:"B(日期)",2:"C(地点)",3:"D(事务)",4:"E(颜色)",5:"F(联系方式)",6:"G(图片)"})
                
                if st.button("✅ 开始批量导入（含图片）", key="import_btn"):
                    success = 0
                    fail = 0
                    fail_reason = []
                    
                    for idx in range(len(df)):
                        try:
                            name = str(df.iloc[idx, 0]).strip() if pd.notna(df.iloc[idx, 0]) else ""
                            time = str(df.iloc[idx, 1]).strip() if pd.notna(df.iloc[idx, 1]) else ""
                            loc = str(df.iloc[idx, 2]).strip() if pd.notna(df.iloc[idx, 2]) else ""
                            contact = str(df.iloc[idx, 5]).strip() if pd.notna(df.iloc[idx, 5]) else ""
                            category = str(df.iloc[idx, 3]).strip() if pd.notna(df.iloc[idx, 3]) else "其他"
                            color = str(df.iloc[idx, 4]).strip() if pd.notna(df.iloc[idx, 4]) else ""
                            image_path = str(df.iloc[idx, 6]).strip() if pd.notna(df.iloc[idx, 6]) else ""

                            if not name or not loc or name == "nan" or loc == "nan":
                                fail += 1
                                fail_reason.append(f"第{idx+3}行：物品名称或地点为空")
                                continue
                            
                            item_type = "found" if "失物招领" in category else "lost"
                            
                            description = f"物品：{name}"
                            if color and color != "nan":
                                description += f" | 颜色：{color}"
                            
                            img_blob = None
                            if image_path and os.path.exists(image_path) and image_path != "nan":
                                try:
                                    with Image.open(image_path) as img:
                                        img_blob = img_to_blob(img)
                                except Exception as e:
                                    print(f"图片读取失败: {e}")
                            
                            c.execute('''INSERT INTO items 
                                        (type, name, category, time, location, description, image, ai_result, publisher, contact, create_time)
                                        VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
                                      (item_type, name, category, time, loc, description, img_blob, "Excel批量导入", "admin", contact, str(datetime.datetime.now())))
                            success += 1
                            
                        except Exception as e:
                            fail += 1
                            fail_reason.append(f"第{idx+3}行：{str(e)}")
                    
                    conn.commit()
                    st.success(f"🎉 导入完成！成功：{success} 条 | 失败：{fail} 条")
                    
                    if fail > 0:
                        st.subheader("❌ 失败详情")
                        for r in fail_reason[:10]:
                            st.warning(r)
            
            except Exception as e:
                st.error(f"❌ 读取失败：{e}")

    conn.close()

# ===================== 入口 =====================
set_style()
init_db()

if "user" not in st.session_state:
    login_page()
else:
    main_page()