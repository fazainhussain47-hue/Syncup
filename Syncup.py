# syncup_full.py
import tkinter as tk
from tkinter import simpledialog, filedialog, messagebox
try:
    from PIL import Image, ImageTk
except ModuleNotFoundError:
    Image = None
    ImageTk = None

import os
import webbrowser
import json
import time
from datetime import datetime, timedelta
# ---------- Files & Defaults ----------
USERS_FILE = "users.txt"
SESSION_FILE = "session.txt"
FEED_FILE = "feed.txt"
FRIENDS_FILE = "friends.txt"
ONLINE_FILE = "online.txt"
CHATS_FILE = "chats.json"
REPORTS_FILE = "reports.json"
BANNED_FILE = "banned_users.json"
ADMINS_FILE = "admins.txt"
ADMINS_PASSWORDS_FILE = "admins_pw.json"
REACTIONS_FILE = "reactions.json"
COMMENTS_FILE = "comments.json"
STORIES_FILE = "stories.json"
FOLLOWS_FILE = "follows.txt"
BLOCKS_FILE = "blocks.txt"
NOTIFS_FILE = "notifications.json"
XP_FILE = "xp.json"
GROUPS_FILE = "groups.json"
SETTINGS_FILE = "settings.json"

# default admin
ADMIN_USERNAME = "hi4"
ADMIN_PASSWORD = "12345"

# ---------- Utilities ----------
def read_lines(path):
    if not os.path.exists(path): return []
    with open(path, "r", encoding="utf-8") as f: return [ln.rstrip("\n") for ln in f]

def write_lines(path, lines):
    with open(path, "w", encoding="utf-8") as f:
        for ln in lines: f.write(str(ln) + "\n")

def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# ---------- Accounts, Admins, Session ----------
def ensure_admin_exists():
    users = load_users()
    if ADMIN_USERNAME not in users:
        save_user(ADMIN_USERNAME, ADMIN_PASSWORD, "default")
    admins = read_lines(ADMINS_FILE)
    if ADMIN_USERNAME not in admins:
        admins.append(ADMIN_USERNAME)
        write_lines(ADMINS_FILE, admins)
    # ensure admin password file exists
    pw = load_json(ADMINS_PASSWORDS_FILE, {})
    if ADMIN_USERNAME not in pw:
        pw[ADMIN_USERNAME] = ADMIN_PASSWORD
        save_json(ADMINS_PASSWORDS_FILE, pw)

def load_users():
    users = {}
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split(":", 2)
                if len(parts) == 3:
                    name, pwd, avatar = parts
                elif len(parts) == 2:
                    name, pwd = parts
                    avatar = "default"
                else:
                    continue
                users[name] = {"password": pwd, "avatar": avatar}
    return users

def save_user(username, password, avatar_path):
    users = load_users()
    users[username] = {"password": password, "avatar": avatar_path}
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        for u in users:
            f.write(f"{u}:{users[u]['password']}:{users[u]['avatar']}\n")

def save_session(username):
    with open(SESSION_FILE, "w", encoding="utf-8") as f:
        f.write(username)

def load_session():
    if os.path.exists(SESSION_FILE):
        with open(SESSION_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    return None

def clear_session():
    if os.path.exists(SESSION_FILE):
        os.remove(SESSION_FILE)

def is_admin(username):
    admins = read_lines(ADMINS_FILE)
    return username in admins

def promote_to_admin(username):
    admins = read_lines(ADMINS_FILE)
    if username not in admins:
        admins.append(username)
        write_lines(ADMINS_FILE, admins)

def demote_admin(username):
    admins = read_lines(ADMINS_FILE)
    if username in admins:
        admins.remove(username)
        write_lines(ADMINS_FILE, admins)

# ---------- Bans & Reports ----------
def load_bans():
    return load_json(BANNED_FILE, {})

def save_bans(bans):
    save_json(BANNED_FILE, bans)

def is_banned(username):
    bans = load_bans()
    entry = bans.get(username)
    if not entry: return False, None
    if entry.get("type") == "permanent":
        return True, "permanent"
    until_ts = entry.get("until")
    if until_ts and time.time() < until_ts:
        return True, until_ts
    # expired: remove
    del bans[username]
    save_bans(bans)
    return False, None

def ban_user(username, days=None, reason=""):
    bans = load_bans()
    if days is None:
        bans[username] = {"type": "permanent", "reason": reason, "ts": int(time.time())}
    else:
        until = int(time.time() + days * 24 * 3600)
        bans[username] = {"type": "temporary", "until": until, "reason": reason, "ts": int(time.time())}
    save_bans(bans)
    add_notification(username, f"You were banned: {reason} (by admin).")

def unban_user(username):
    bans = load_bans()
    if username in bans:
        del bans[username]
        save_bans(bans)
        add_notification(username, "Your ban has been lifted by an admin.")

def load_reports():
    return load_json(REPORTS_FILE, [])

def save_reports(reports):
    save_json(REPORTS_FILE, reports)

def add_report(reporter, target, reason, post_index=None):
    reports = load_reports()
    reports.append({
        "reporter": reporter,
        "target": target,
        "reason": reason,
        "post_index": post_index,
        "ts": int(time.time())
    })
    save_reports(reports)
    # notify admins
    for a in read_lines(ADMINS_FILE):
        add_notification(a, f"New report submitted: {reporter}→{target}: {reason}")

# ---------- Online tracking ----------
def add_online(username):
    online = set(read_lines(ONLINE_FILE))
    online.add(username)
    write_lines(ONLINE_FILE, sorted(list(online)))

def remove_online(username):
    online = set(read_lines(ONLINE_FILE))
    if username in online:
        online.remove(username)
    write_lines(ONLINE_FILE, sorted(list(online)))

def load_online():
    return set(read_lines(ONLINE_FILE))

# ---------- Friends/Follow/Block ----------
def load_friends():
    friends_data = {}
    if os.path.exists(FRIENDS_FILE):
        with open(FRIENDS_FILE, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split(":", 2)
                if len(parts) != 3:
                    continue
                user, friend, status = parts
                friends_data.setdefault(user, []).append({"friend": friend, "status": status})
    return friends_data

def save_friends_data(friends_data):
    with open(FRIENDS_FILE, "w", encoding="utf-8") as f:
        for u, lst in friends_data.items():
            for item in lst:
                f.write(f"{u}:{item['friend']}:{item['status']}\n")

def get_friends_list(username):
    friends_data = load_friends()
    return [item["friend"] for item in friends_data.get(username, []) if item["status"] == "accepted"]

def send_friend_request(from_user, to_user):
    users = load_users()
    if to_user not in users:
        return False, "User not found."
    if from_user == to_user:
        return False, "Cannot add yourself."
    friends_data = load_friends()
    for item in friends_data.get(from_user, []):
        if item["friend"] == to_user:
            if item["status"] == "accepted":
                return False, "Already friends."
            if item["status"] == "pending":
                return False, "Request already sent."
    # reciprocal acceptance if they already requested
    for item in friends_data.get(to_user, []):
        if item["friend"] == from_user and item["status"] == "pending":
            friends_data.setdefault(from_user, []).append({"friend": to_user, "status": "accepted"})
            for x in friends_data[to_user]:
                if x["friend"] == from_user and x["status"] == "pending":
                    x["status"] = "accepted"
            save_friends_data(friends_data)
            return True, "Request accepted automatically (they had sent you a request)."
    friends_data.setdefault(from_user, []).append({"friend": to_user, "status": "pending"})
    save_friends_data(friends_data)
    add_notification(to_user, f"{from_user} sent you a friend request.")
    return True, "Friend request sent."

# follow/unfollow (simple file: follower:followee)
def load_follows():
    out = {}
    for ln in read_lines(FOLLOWS_FILE):
        parts = ln.split(":")
        if len(parts) == 2:
            follower, followee = parts
            out.setdefault(follower, set()).add(followee)
    return out

def save_follows(follows):
    lines = []
    for follower, setf in follows.items():
        for followee in setf:
            lines.append(f"{follower}:{followee}")
    write_lines(FOLLOWS_FILE, lines)

def follow(follower, followee):
    if follower == followee:
        return False, "Cannot follow yourself."
    follows = load_follows()
    follows.setdefault(follower, set()).add(followee)
    save_follows(follows)
    add_notification(followee, f"{follower} started following you.")
    return True, "Followed."

def unfollow(follower, followee):
    follows = load_follows()
    if follower in follows and followee in follows[follower]:
        follows[follower].remove(followee)
        save_follows(follows)
        return True, "Unfollowed."
    return False, "Not following."

# block/unblock
def load_blocks():
    out = {}
    for ln in read_lines(BLOCKS_FILE):
        parts = ln.split(":")
        if len(parts) == 2:
            blocker, blocked = parts
            out.setdefault(blocker, set()).add(blocked)
    return out

def save_blocks(blocks):
    lines = []
    for b, setb in blocks.items():
        for u in setb:
            lines.append(f"{b}:{u}")
    write_lines(BLOCKS_FILE, lines)

def block_user(blocker, blocked):
    blocks = load_blocks()
    blocks.setdefault(blocker, set()).add(blocked)
    save_blocks(blocks)
    return True

def unblock_user(blocker, blocked):
    blocks = load_blocks()
    if blocker in blocks and blocked in blocks[blocker]:
        blocks[blocker].remove(blocked)
        save_blocks(blocks)
        return True
    return False

def is_blocked(by_user, target_user):
    blocks = load_blocks()
    return target_user in blocks.get(by_user, set())

# ---------- Feed, Reactions, Comments, Stories ----------
def load_feed():
    posts = []
    if os.path.exists(FEED_FILE):
        with open(FEED_FILE, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split("|")
                username = parts[0] if len(parts) > 0 else ""
                text = parts[1] if len(parts) > 1 else ""
                image = parts[2] if len(parts) > 2 else ""
                video = parts[3] if len(parts) > 3 else ""
                ts = int(parts[4]) if len(parts) > 4 and parts[4].isdigit() else 0
                posts.append({"user": username, "text": text, "image": image, "video": video, "ts": ts})
    return posts

def save_post(username, text, image_path="", video_path=""):
    ts = int(time.time())
    with open(FEED_FILE, "a", encoding="utf-8") as f:
        f.write(f"{username}|{text}|{image_path}|{video_path}|{ts}\n")
    # give xp for posting
    add_xp(username, 10)

def delete_post_by_index(idx):
    posts = load_feed()
    if idx < 0 or idx >= len(posts): return False
    posts.pop(idx)
    with open(FEED_FILE, "w", encoding="utf-8") as f:
        for p in posts:
            f.write(f"{p['user']}|{p['text']}|{p['image']}|{p['video']}|{p.get('ts',0)}\n")
    return True

def delete_all_posts_of_user(target_user):
    posts = load_feed()
    posts = [p for p in posts if p.get("user") != target_user]
    with open(FEED_FILE, "w", encoding="utf-8") as f:
        for p in posts:
            f.write(f"{p['user']}|{p['text']}|{p['image']}|{p['video']}|{p.get('ts',0)}\n")

# reactions: {post_idx: {user: 'like'}}
def load_reactions():
    return load_json(REACTIONS_FILE, {})

def save_reactions(r):
    save_json(REACTIONS_FILE, r)

def toggle_like(post_idx, username):
    r = load_reactions()
    post_key = str(post_idx)
    r.setdefault(post_key, {})
    if username in r[post_key]:
        del r[post_key][username]
        save_reactions(r)
        return False
    else:
        r[post_key][username] = "like"
        save_reactions(r)
        add_xp(r= None, username=username, points=2)
        return True

# comments: {post_idx: [ {user, text, ts} ]}
def load_comments():
    return load_json(COMMENTS_FILE, {})

def save_comments(c):
    save_json(COMMENTS_FILE, c)

def add_comment(post_idx, username, text):
    c = load_comments()
    k = str(post_idx)
    c.setdefault(k, []).append({"user": username, "text": text, "ts": int(time.time())})
    save_comments(c)
    add_xp(username, 1)
    # notify post owner
    posts = load_feed()
    if 0 <= post_idx < len(posts):
        owner = posts[post_idx]["user"]
        add_notification(owner, f"{username} commented on your post.")

# stories: list of {user, path, ts, type}
def load_stories():
    stories = load_json(STORIES_FILE, [])
    # cleanup older than 24 hours
    now = time.time()
    stories = [s for s in stories if now - s.get("ts",0) < 24*3600]
    save_json(STORIES_FILE, stories)
    return stories

def save_story_entry(entry):
    stories = load_json(STORIES_FILE, [])
    stories.append(entry)
    save_json(STORIES_FILE, stories)

def add_story(username, path, type_="image"):
    entry = {"user": username, "path": path, "ts": int(time.time()), "type": type_}
    save_story_entry(entry)

# ---------- Notifications & XP ----------
def load_notifications():
    return load_json(NOTIFS_FILE, {})

def save_notifications(n):
    save_json(NOTIFS_FILE, n)

def add_notification(username, text):
    notifs = load_notifications()
    notifs.setdefault(username, []).append({"text": text, "ts": int(time.time()), "read": False})
    save_notifications(notifs)

def get_user_notifications(username):
    notifs = load_notifications()
    return notifs.get(username, [])

def mark_notifications_read(username):
    notifs = load_notifications()
    lst = notifs.get(username, [])
    for i in lst: i["read"] = True
    notifs[username] = lst
    save_notifications(notifs)

def load_xp():
    return load_json(XP_FILE, {})

def save_xp(xp):
    save_json(XP_FILE, xp)

def add_xp(username, points=1, r=None):
    xp = load_xp()
    xp[username] = xp.get(username, 0) + points
    save_xp(xp)

# ---------- Groups ----------
def load_groups():
    return load_json(GROUPS_FILE, {})

def save_groups(g):
    save_json(GROUPS_FILE, g)

def create_group(name, owner):
    groups = load_groups()
    if name in groups: return False, "Group exists"
    groups[name] = {"owner": owner, "members": [owner], "messages": []}
    save_groups(groups)
    return True, "Group created"

def add_group_member(group, user):
    groups = load_groups()
    if group not in groups: return False
    if user not in groups[group]["members"]:
        groups[group]["members"].append(user)
    save_groups(groups)
    return True

def add_group_message(group, from_user, text, attachment=""):
    groups = load_groups()
    if group not in groups: return False
    entry = {"from": from_user, "text": text, "attachment": attachment, "ts": int(time.time())}
    groups[group]["messages"].append(entry)
    save_groups(groups)
    # notify members
    for m in groups[group]["members"]:
        if m != from_user:
            add_notification(m, f"New message in group {group} from {from_user}")
    return True

# ---------- Settings ----------
def load_settings():
    return load_json(SETTINGS_FILE, {"theme":"dark"})

def save_settings(s):
    save_json(SETTINGS_FILE, s)

# ---------- GUI: Login & Main App (with added features) ----------
def login_screen():
    login_win = tk.Tk()
    login_win.title("🔥 SyncUp Login")
    login_win.geometry("450x600")
    login_win.configure(bg="#121212")
    login_win.resizable(False, False)

    tk.Label(login_win, text="🔥 Welcome to SyncUp", font=("Helvetica", 22, "bold"), fg="white", bg="#121212").pack(pady=20)
    tk.Label(login_win, text="Username", font=("Helvetica", 12), fg="white", bg="#121212").pack(pady=(10, 5))
    username_entry = tk.Entry(login_win, font=("Helvetica", 14), bg="#1e1f25", fg="white", insertbackground="white")
    username_entry.pack(ipady=8, ipadx=10, pady=5)

    tk.Label(login_win, text="Password", font=("Helvetica", 12), fg="white", bg="#121212").pack(pady=(10, 5))
    password_entry = tk.Entry(login_win, font=("Helvetica", 14), bg="#1e1f25", fg="white", insertbackground="white", show="*")
    password_entry.pack(ipady=8, ipadx=10, pady=5)

    msg_label = tk.Label(login_win, text="", font=("Helvetica", 10), fg="red", bg="#121212")
    msg_label.pack(pady=5)

    avatar_path = [None]
    avatar_label = tk.Label(login_win, bg="#121212")
    avatar_label.pack(pady=5)

    def select_avatar():
        path = filedialog.askopenfilename(title="Select Avatar", filetypes=[("Image files", "*.png;*.jpg;*.jpeg")])
        if path:
            avatar_path[0] = path
            try:
                img = Image.open(path).resize((80, 80))
                img = ImageTk.PhotoImage(img)
                avatar_label.config(image=img)
                avatar_label.image = img
            except Exception:
                pass

    tk.Button(login_win, text="Select Avatar", command=select_avatar, bg="#5865f2", fg="white").pack(pady=5)

    def do_login():
        users = load_users()
        u, p = username_entry.get().strip(), password_entry.get().strip()
        if u in users and users[u]["password"] == p:
            banned, reason = is_banned(u)
            if banned:
                if reason == "permanent":
                    messagebox.showerror("Banned", "Your account is permanently banned.")
                else:
                    until = reason
                    if isinstance(until, (int, float)):
                        dt = datetime.fromtimestamp(until).strftime("%Y-%m-%d %H:%M:%S")
                        messagebox.showerror("Banned", f"Your account is banned until {dt}.")
                    else:
                        messagebox.showerror("Banned", "Your account is banned.")
                return
            save_session(u)
            add_online(u)
            login_win.destroy()
            open_main_app(u)
        else:
            msg_label.config(text="❌ Invalid username or password")

    def do_register():
        users = load_users()
        u, p = username_entry.get().strip(), password_entry.get().strip()
        if not u or not p:
            msg_label.config(text="⚠ Please enter username & password")
            return
        if u in users:
            msg_label.config(text="❌ Username already exists")
        else:
            save_user(u, p, avatar_path[0] if avatar_path[0] else "default")
            msg_label.config(fg="green", text="✅ Account created! You can login now.")
            add_notification(u, "Welcome to SyncUp! Your account was created.")

    tk.Button(login_win, text="Login", command=do_login, font=("Helvetica", 12, "bold"), bg="#5865f2", fg="white", activebackground="#4752c4", width=15).pack(pady=10)
    tk.Button(login_win, text="Register", command=do_register, font=("Helvetica", 12, "bold"), bg="#40444b", fg="white", activebackground="#2f3136", width=15).pack(pady=5)

    login_win.mainloop()

# ---------- Main App with extended features ----------
def open_main_app(USERNAME):
    settings = load_settings()
    theme = settings.get("theme","dark")
    # color scheme (very simple)
    if theme == "dark":
        bg_main = "#121212"; panel = "#2f3136"; accent = "#5865f2"; card="#40444b"; txt="white"
    else:
        bg_main = "#f2f2f2"; panel = "#eaeaea"; accent = "#3b82f6"; card="#ffffff"; txt="black"

    root = tk.Tk()
    root.title("🔥 SyncUp")
    root.state("zoomed")
    root.configure(bg=bg_main)

    content_frames = {}

    def switch_tab(tab_name):
        for t, frame in content_frames.items():
            frame.pack_forget()
        content_frames[tab_name].pack(fill="both", expand=True, padx=20, pady=20)

    # Sidebar
    sidebar = tk.Frame(root, bg=panel, width=80)
    sidebar.pack(side="left", fill="y")

    profile_frame = tk.Frame(sidebar, bg=panel)
    profile_frame.pack(side="bottom", pady=20)
    profile_pic_label = tk.Label(profile_frame, text="👤", font=("Helvetica", 28), bg=panel, fg=txt)
    profile_pic_label.pack()
    username_label = tk.Label(profile_frame, text=USERNAME, bg=panel, fg=txt, font=("Helvetica", 10, "bold"))
    username_label.pack()

    def do_logout():
        remove_online(USERNAME)
        clear_session()
        root.destroy()
        login_screen()

    tk.Button(profile_frame, text="🚪 Logout", command=do_logout, bg=card, fg=txt).pack(pady=5)

    nav_frame = tk.Frame(sidebar, bg=panel)
    nav_frame.pack(pady=40)

    def nav_button(icon, tab):
        btn = tk.Button(nav_frame, text=icon, command=lambda: switch_tab(tab))
        btn.config(font=("Helvetica", 18), width=2, height=1, bg=card, fg=txt, bd=0, relief="flat")
        btn.pack(pady=10)
        return btn

    btn_youtube = nav_button("🎬", "YouTube")
    btn_chat = nav_button("💬", "Chat")
    btn_groups = nav_button("👥", "Groups")
    btn_friends = nav_button("🧑‍🤝‍🧑", "Friends")
    btn_feed = nav_button("📰", "Feed")
    btn_settings = nav_button("⚙", "Settings")

    if is_admin(USERNAME):
        btn_admin = nav_button("🔒", "Admin")

    main_area = tk.Frame(root, bg=bg_main)
    main_area.pack(side="right", fill="both", expand=True)

    # ---------------- YouTube Tab ----------------
    youtube_frame = tk.Frame(main_area, bg=panel)
    tk.Label(youtube_frame, text="🎬 YouTube Player", font=("Helvetica", 20, "bold"), fg=txt, bg=panel).pack(pady=20)

    def play_youtube():
        url = simpledialog.askstring("YouTube", "Enter YouTube URL:")
        if url:
            webbrowser.open(url)

    tk.Button(youtube_frame, text="▶ Play Video", command=play_youtube, bg=accent, fg="white").pack(pady=40, ipadx=20, ipady=10)
    content_frames["YouTube"] = youtube_frame

    # ---------------- Chat Tab ----------------
    chat_frame = tk.Frame(main_area, bg=panel)
    tk.Label(chat_frame, text="💬 Private Chat", font=("Helvetica", 20, "bold"), fg=txt, bg=panel).pack(pady=10)

    chat_left = tk.Frame(chat_frame, bg=panel, width=300)
    chat_left.pack(side="left", fill="y", padx=(10,5), pady=10)
    tk.Label(chat_left, text="Friends & Search", font=("Helvetica", 14, "bold"), fg=txt, bg=panel).pack(pady=(5,10))

    search_var = tk.StringVar()
    search_entry = tk.Entry(chat_left, textvariable=search_var, bg=card, fg=txt)
    search_entry.pack(fill="x", padx=6, pady=(0,6))

    chat_friends_list = tk.Listbox(chat_left, bg=card, fg=txt, width=30, height=20, font=("Helvetica", 11))
    chat_friends_list.pack(padx=6, pady=5, fill="y", expand=True)

    def on_search(*args):
        q = search_var.get().strip().lower()
        chat_friends_list.delete(0, "end")
        fl = get_friends_list(USERNAME)
        online = load_online()
        for f in fl:
            if q and q not in f.lower():
                continue
            status = "🟢" if f in online else "🔴"
            chat_friends_list.insert("end", f"{f} {status}")

    search_var.trace_add("write", on_search)

    def refresh_chat_friends():
        search_var.set("")
        on_search()

    def on_friend_double_click(event):
        sel = chat_friends_list.curselection()
        if not sel: return
        item = chat_friends_list.get(sel[0])
        friend_name = item.split()[0]
        open_private_chat(friend_name)

    chat_friends_list.bind("<Double-Button-1>", on_friend_double_click)
    tk.Button(chat_left, text="Refresh", command=refresh_chat_friends, bg=card, fg=txt).pack(pady=6)

    chat_right = tk.Frame(chat_frame, bg=panel)
    chat_right.pack(side="right", fill="both", expand=True, padx=(5,10), pady=10)
    header_label = tk.Label(chat_right, text="No friend selected", font=("Helvetica", 16, "bold"), fg=txt, bg=panel)
    header_label.pack(pady=(5,10))

    msg_canvas = tk.Canvas(chat_right, bg=panel, highlightthickness=0)
    msg_scroll = tk.Scrollbar(chat_right, orient="vertical", command=msg_canvas.yview)
    msg_scroll.pack(side="right", fill="y")
    msg_canvas.pack(side="left", fill="both", expand=True)
    msg_inner = tk.Frame(msg_canvas, bg=panel)
    msg_canvas.create_window((0,0), window=msg_inner, anchor="nw")
    msg_canvas.configure(yscrollcommand=msg_scroll.set)

    def on_msgs_config(event):
        msg_canvas.configure(scrollregion=msg_canvas.bbox("all"))
    msg_inner.bind("<Configure>", on_msgs_config)

    bottom_frame = tk.Frame(chat_right, bg=panel)
    bottom_frame.pack(fill="x", pady=(6,0), padx=6)
    attached_path = [None]
    def attach_file():
        path = filedialog.askopenfilename(filetypes=[("Image files", "*.png;*.jpg;*.jpeg;*.gif"), ("All files","*.*")])
        if path:
            attached_path[0] = path
            attach_label.config(text=os.path.basename(path))
        else:
            attached_path[0] = None
            attach_label.config(text="Attach")

    attach_btn = tk.Button(bottom_frame, text="Attach", command=attach_file, bg=card, fg=txt)
    attach_btn.pack(side="left", padx=(0,6))
    attach_label = tk.Label(bottom_frame, text="Attach", bg=panel, fg=txt)
    attach_label.pack(side="left", padx=(0,10))

    chat_entry = tk.Entry(bottom_frame, font=("Helvetica", 13), bg=card, fg=txt)
    chat_entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0,6))

    def add_chat_bubble(sender, text, attachment_path, ts):
        container = tk.Frame(msg_inner, bg=panel, pady=6)
        align = "e" if sender == USERNAME else "w"
        container.pack(fill="x", anchor=align, padx=8, pady=2)
        bubble_bg = accent if sender == USERNAME else card
        txt_fg = "white" if sender == USERNAME else txt
        bubble = tk.Frame(container, bg=bubble_bg, padx=8, pady=6)
        if sender == USERNAME: bubble.pack(anchor="e", padx=10)
        else: bubble.pack(anchor="w", padx=10)
        if sender != USERNAME:
            tk.Label(bubble, text=f"{sender}", bg=bubble_bg, fg=txt_fg, font=("Helvetica", 9, "bold")).pack(anchor="w")
        if text:
            tk.Label(bubble, text=text, wraplength=520, justify="left", bg=bubble_bg, fg=txt_fg, font=("Helvetica", 12)).pack(anchor="w")
        if attachment_path:
            if os.path.exists(attachment_path):
                try:
                    img = Image.open(attachment_path)
                    img.thumbnail((300,200))
                    imgtk = ImageTk.PhotoImage(img)
                    lbl = tk.Label(bubble, image=imgtk, bg=bubble_bg)
                    lbl.image = imgtk
                    lbl.pack(anchor="w", pady=(6,0))
                except Exception:
                    tk.Label(bubble, text="[Attachment]", bg=bubble_bg, fg=txt_fg).pack(anchor="w")
            else:
                tk.Label(bubble, text="[Attachment missing]", bg=bubble_bg, fg="red").pack(anchor="w")
        timestr = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))
        tk.Label(bubble, text=timestr, bg=bubble_bg, fg=txt_fg, font=("Helvetica", 8)).pack(anchor="e", pady=(6,0))
        msg_canvas.update_idletasks()
        msg_canvas.yview_moveto(1.0)

    selected_chat_friend = [None]
    def open_private_chat(friend_name):
        # block checks
        if is_blocked(friend_name, USERNAME):
            messagebox.showerror("Blocked", f"{friend_name} has blocked you; cannot open chat.")
            return
        selected_chat_friend[0] = friend_name
        header_label.config(text=f"Chat — {friend_name}")
        for w in msg_inner.winfo_children(): w.destroy()
        # call button
        for w in header_label.master.winfo_children():
            if isinstance(w, tk.Button) and w.cget("text") in ("📞 Call","📞 Calling"):
                w.destroy()
        def call_now(): simulate_call(friend_name)
        call_button = tk.Button(header_label.master, text="📞 Call", command=call_now, bg=card, fg=txt)
        call_button.pack(pady=(0,10))
        # load messages
        conv = load_chats()
        messages = conv.get(USERNAME, {}).get(friend_name, [])
        try: conv_sorted = sorted(messages, key=lambda x: x.get("ts",0))
        except: conv_sorted = messages
        for m in conv_sorted:
            add_chat_bubble(m.get("sender"), m.get("text",""), m.get("attachment",""), m.get("ts",0))
        attached_path[0] = None
        attach_label.config(text="Attach")

    def send_private():
        banned, _ = is_banned(USERNAME)
        if banned:
            messagebox.showerror("Banned","You are banned and cannot send messages.")
            return
        friend = selected_chat_friend[0]
        if not friend:
            messagebox.showwarning("No Friend Selected","Select a friend.")
            return
        if is_blocked(friend, USERNAME):
            messagebox.showerror("Blocked", f"{friend} has blocked you.")
            return
        msg = chat_entry.get().strip()
        att = attached_path[0] if attached_path[0] else ""
        if not msg and not att: return
        append_chat_message(USERNAME, friend, msg, att)
        add_chat_bubble(USERNAME, msg, att, int(time.time()))
        chat_entry.delete(0,"end")
        attached_path[0] = None
        attach_label.config(text="Attach")
        add_xp(USERNAME, 1)

    def append_chat_message(from_user, to_user, message_text, attachment=""):
        chats = load_json(CHATS_FILE, {})
        ts = int(time.time())
        entry = {"sender": from_user, "text": message_text, "attachment": attachment, "ts": ts}
        chats.setdefault(from_user, {}).setdefault(to_user, []).append(entry)
        chats.setdefault(to_user, {}).setdefault(from_user, []).append(entry.copy())
        save_json(CHATS_FILE, chats)

    def load_chats():
        return load_json(CHATS_FILE, {})

    def simulate_call(target):
        call_win = tk.Toplevel(root)
        call_win.title(f"Calling {target}...")
        call_win.geometry("300x180")
        call_win.configure(bg=panel)
        tk.Label(call_win, text=f"Calling {target}...", font=("Helvetica", 14), fg=txt, bg=panel).pack(pady=10)
        status_lbl = tk.Label(call_win, text="Ringing...", font=("Helvetica", 12), fg=txt, bg=panel)
        status_lbl.pack(pady=10)
        def accept():
            status_lbl.config(text="Call connected (simulated).")
            accept_btn.config(state="disabled")
            decline_btn.config(text="End", command=call_win.destroy)
        def decline():
            call_win.destroy()
        accept_btn = tk.Button(call_win, text="Accept", command=accept, bg="#43b581", fg="white")
        accept_btn.pack(side="left", expand=True, padx=10, pady=20)
        decline_btn = tk.Button(call_win, text="Decline", command=decline, bg="#e53935", fg="white")
        decline_btn.pack(side="right", expand=True, padx=10, pady=20)

    chat_entry.bind("<Return>", lambda e: send_private())
    send_btn = tk.Button(bottom_frame, text="Send", command=send_private, bg="#43b581", fg="white")
    send_btn.pack(side="right", padx=(6,0))
    refresh_chat_friends()
    content_frames["Chat"] = chat_frame

    # ---------------- Groups Tab ----------------
    groups_frame = tk.Frame(main_area, bg=panel)
    tk.Label(groups_frame, text="👥 Groups", font=("Helvetica", 20, "bold"), fg=txt, bg=panel).pack(pady=10)
    group_listbox = tk.Listbox(groups_frame, bg=card, fg=txt, width=60, height=10)
    group_listbox.pack(pady=10)
    def load_groups_ui():
        group_listbox.delete(0,"end")
        groups = load_groups()
        for name, data in groups.items():
            group_listbox.insert("end", f"{name} (owner: {data.get('owner')})")
    def create_group_ui():
        nm = simpledialog.askstring("Create Group", "Group name:")
        if not nm: return
        ok, msg = create_group(nm, USERNAME)
        messagebox.showinfo("Create Group", msg)
        load_groups_ui()
    def join_group_ui():
        sel = group_listbox.curselection()
        if not sel: return
        name = group_listbox.get(sel[0]).split(" ")[0]
        add_group_member(name, USERNAME)
        messagebox.showinfo("Group", f"Joined {name}")
    def open_group_chat():
        sel = group_listbox.curselection()
        if not sel: return
        name = group_listbox.get(sel[0]).split(" ")[0]
        open_group_window(name)
    tk.Button(groups_frame, text="Create Group", command=create_group_ui, bg=card, fg=txt).pack(side="left", padx=6)
    tk.Button(groups_frame, text="Join Group", command=join_group_ui, bg=card, fg=txt).pack(side="left", padx=6)
    tk.Button(groups_frame, text="Open Group Chat", command=open_group_chat, bg=card, fg=txt).pack(side="left", padx=6)
    load_groups_ui()
    content_frames["Groups"] = groups_frame

    def open_group_window(group_name):
        groups = load_groups()
        if group_name not in groups:
            messagebox.showerror("Group", "Group not found.")
            return
        win = tk.Toplevel(root)
        win.title(f"Group: {group_name}")
        win.geometry("700x500")
        frame = tk.Frame(win, bg=panel); frame.pack(fill="both", expand=True)
        msgs_canvas = tk.Canvas(frame, bg=panel); msgs_canvas.pack(side="left", fill="both", expand=True)
        msgs_inner = tk.Frame(msgs_canvas, bg=panel)
        msgs_canvas.create_window((0,0), window=msgs_inner, anchor="nw")
        scroll = tk.Scrollbar(frame, orient="vertical", command=msgs_canvas.yview); scroll.pack(side="right", fill="y")
        msgs_canvas.configure(yscrollcommand=scroll.set)
        def oncf(e): msgs_canvas.configure(scrollregion=msgs_canvas.bbox("all"))
        msgs_inner.bind("<Configure>", oncf)
        for m in groups[group_name]["messages"]:
            fr = tk.Frame(msgs_inner, bg=card, pady=6); fr.pack(fill="x", padx=10, pady=4)
            tk.Label(fr, text=f"{m['from']} — {time.strftime('%Y-%m-%d %H:%M', time.localtime(m['ts']))}", bg=card, fg=txt).pack(anchor="w")
            if m.get("text"):
                tk.Label(fr, text=m["text"], bg=card, fg=txt, wraplength=600, justify="left").pack(anchor="w")
        entry = tk.Entry(win, bg=card, fg=txt); entry.pack(fill="x", padx=10, pady=6)
        def sendg():
            txt = entry.get().strip()
            if not txt: return
            add_group_message(group_name, USERNAME, txt)
            tk.Label(msgs_inner, text=f"{USERNAME}: {txt}", bg=card, fg=txt).pack(anchor="w", padx=6, pady=2)
            entry.delete(0,"end")
        tk.Button(win, text="Send", command=sendg, bg=card, fg=txt).pack(pady=4)

    # ---------------- Friends Tab ----------------
    friends_frame = tk.Frame(main_area, bg=panel)
    tk.Label(friends_frame, text="👥 Friends & Follow", font=("Helvetica", 20, "bold"), fg=txt, bg=panel).pack(pady=10)
    friends_listbox = tk.Listbox(friends_frame, bg=card, fg=txt, width=40, height=15)
    friends_listbox.pack(pady=10)
    def refresh_friends_list():
        friends_listbox.delete(0,"end")
        friends = get_friends_list(USERNAME)
        online = load_online()
        for f in friends:
            status = "🟢" if f in online else "🔴"
            friends_listbox.insert("end", f"{f}    {status}")
    def handle_add_friend():
        target = simpledialog.askstring("Add Friend", "Enter friend's username:")
        if not target: return
        success, msg = send_friend_request(USERNAME, target)
        messagebox.showinfo("Add Friend", msg)
        refresh_friends_list()
    def handle_follow():
        target = simpledialog.askstring("Follow", "Enter username to follow:")
        if not target: return
        ok, msg = follow(USERNAME, target)
        messagebox.showinfo("Follow", msg)
    tk.Button(friends_frame, text="Add Friend", command=handle_add_friend, bg=card, fg=txt).pack(side="left", padx=6)
    tk.Button(friends_frame, text="Follow", command=handle_follow, bg=card, fg=txt).pack(side="left", padx=6)
    tk.Button(friends_frame, text="Refresh", command=refresh_friends_list, bg=card, fg=txt).pack(side="left", padx=6)
    refresh_friends_list()
    content_frames["Friends"] = friends_frame

    # ---------------- Feed Tab ----------------
    feed_frame = tk.Frame(main_area, bg=panel)
    tk.Label(feed_frame, text="📰 Public Feed", font=("Helvetica", 20, "bold"), fg=txt, bg=panel).pack(pady=10)

    # Stories strip
    stories_strip = tk.Frame(feed_frame, bg=panel)
    stories_strip.pack(fill="x", padx=10)
    def refresh_stories_strip():
        for w in stories_strip.winfo_children(): w.destroy()
        stories = load_stories()
        shown = {}
        for s in stories:
            if s["user"] in shown: continue
            shown[s["user"]] = s
            btn = tk.Button(stories_strip, text=s["user"], command=lambda u=s["user"]: show_user_stories(u), bg=card, fg=txt)
            btn.pack(side="left", padx=4)
    def show_user_stories(user):
        stories = [s for s in load_stories() if s["user"]==user]
        if not stories:
            messagebox.showinfo("Stories", "No stories.")
            return
        win = tk.Toplevel(root); win.title(f"{user}'s stories"); win.geometry("500x500")
        frm = tk.Frame(win, bg=panel); frm.pack(fill="both", expand=True)
        for s in stories:
            if s["type"]=="image" and os.path.exists(s["path"]):
                try:
                    img = Image.open(s["path"]).resize((450,300))
                    imgtk = ImageTk.PhotoImage(img)
                    lbl = tk.Label(frm, image=imgtk); lbl.image = imgtk; lbl.pack(pady=6)
                except: tk.Label(frm, text="[story image error]").pack()
            else:
                tk.Label(frm, text=f"Story: {s['path']}").pack()

    refresh_stories_strip()

    feed_canvas = tk.Canvas(feed_frame, bg=panel, highlightthickness=0)
    feed_scroll = tk.Scrollbar(feed_frame, orient="vertical", command=feed_canvas.yview)
    feed_scroll.pack(side="right", fill="y")
    feed_canvas.pack(side="left", fill="both", expand=True)
    feed_inner = tk.Frame(feed_canvas, bg=panel)
    feed_canvas.create_window((0,0), window=feed_inner, anchor="nw")
    feed_canvas.configure(yscrollcommand=feed_scroll.set)
    def on_feed_cfg(e): feed_canvas.configure(scrollregion=feed_canvas.bbox("all"))
    feed_inner.bind("<Configure>", on_feed_cfg)

    post_entry = tk.Entry(feed_frame, font=("Helvetica", 14), bg=card, fg=txt)
    post_entry.pack(fill="x", padx=20, ipady=6, pady=(10, 0))
    image_path_var = [""]
    video_path_var = [""]

    def select_image():
        path = filedialog.askopenfilename(filetypes=[("Image files","*.png;*.jpg;*.jpeg")])
        if path:
            image_path_var[0] = path
            messagebox.showinfo("Image Selected","Image ready to post!")

    def select_video():
        path = filedialog.askopenfilename(filetypes=[("Video files","*.mp4;*.mov;*.avi")])
        if path:
            video_path_var[0] = path
            messagebox.showinfo("Video Selected","Video ready to post!")

    def add_feed_post(username, text, image_path="", video_path="", index=None):
        frame = tk.Frame(feed_inner, bg=card, pady=8)
        frame.pack(fill="x", padx=10, pady=6)
        header = tk.Frame(frame, bg=card); header.pack(fill="x")
        tk.Label(header, text=f"{username}", bg=card, fg=txt, font=("Helvetica",11,"bold")).pack(side="left")
        # report
        def do_report(target=username, idx=index):
            reason = simpledialog.askstring("Report", f"Report {target} — reason:")
            if not reason: return
            add_report(USERNAME, target, reason, post_index=idx)
            messagebox.showinfo("Reported", "Report submitted to admins.")
        tk.Button(header, text="Report", command=do_report, bg="#f39c12", fg="white").pack(side="right", padx=4)
        # delete if owner or admin
        if username == USERNAME or is_admin(USERNAME):
            def do_delete(idx=index):
                if messagebox.askyesno("Delete Post","Delete this post?"):
                    if delete_post_by_index(idx):
                        messagebox.showinfo("Deleted","Post deleted.")
                        load_feed_ui()
                    else:
                        messagebox.showerror("Error","Couldn't delete post.")
            tk.Button(header, text="Delete", command=do_delete, bg="#e53935", fg="white").pack(side="right", padx=4)
        tk.Label(frame, text=text, bg=card, fg=txt, wraplength=900, justify="left").pack(anchor="w")
        if image_path:
            try:
                if os.path.exists(image_path):
                    img = Image.open(image_path).resize((300,200))
                    imgtk = ImageTk.PhotoImage(img)
                    lbl = tk.Label(frame, image=imgtk, bg=card)
                    lbl.image = imgtk; lbl.pack(anchor="w", pady=6)
                else:
                    tk.Label(frame, text="[Image not found]", bg=card, fg="red").pack(anchor="w")
            except Exception:
                tk.Label(frame, text="[Image error]", bg=card, fg="red").pack(anchor="w")
        if video_path:
            def play_video(path=video_path):
                if os.path.exists(path):
                    webbrowser.open(path)
                else:
                    messagebox.showerror("Video","Video file not found.")
            tk.Button(frame, text=f"▶ Play Video: {os.path.basename(video_path)}", command=play_video, bg=accent, fg="white").pack(anchor="w", pady=5)
        # reactions + comments display
        posts = load_feed()
        # index might be passed, otherwise compute newest index
        pidx = index if index is not None else len(posts)-1
        reactions = load_reactions()
        likes = len(reactions.get(str(pidx), {}))
        react_frame = tk.Frame(frame, bg=card); react_frame.pack(fill="x", pady=(6,0))
        like_btn = tk.Button(react_frame, text=f"❤ {likes}", command=lambda idx=pidx: toggle_like_ui(idx, like_btn, likes_lbl), bg=card, fg=txt)
        like_btn.pack(side="left", padx=6)
        likes_lbl = tk.Label(react_frame, text=f"{likes} likes", bg=card, fg=txt); likes_lbl.pack(side="left")
        comment_btn = tk.Button(react_frame, text="Comment", command=lambda idx=pidx: comment_ui(idx), bg=card, fg=txt)
        comment_btn.pack(side="left", padx=6)
        # show recent comments count
        comments = load_comments()
        ccount = len(comments.get(str(pidx), []))
        tk.Label(react_frame, text=f"{ccount} comments", bg=card, fg=txt).pack(side="left", padx=6)

    def toggle_like_ui(post_idx, btn, lbl):
        liked = toggle_like(post_idx, USERNAME)
        reactions = load_reactions()
        cnt = len(reactions.get(str(post_idx), {}))
        btn.config(text=f"❤ {cnt}")
        lbl.config(text=f"{cnt} likes")

    def comment_ui(post_idx):
        text = simpledialog.askstring("Comment", "Enter comment:")
        if not text: return
        add_comment(post_idx, USERNAME, text)
        messagebox.showinfo("Commented","Comment added.")

    def load_feed_ui():
        for w in feed_inner.winfo_children(): w.destroy()
        refresh_stories_strip()
        posts = load_feed()
        # show newest first
        for idx, post in enumerate(posts):
            add_feed_post(post["user"], post["text"], post["image"], post["video"], index=idx)

    def post_feed():
        banned, _ = is_banned(USERNAME)
        if banned:
            messagebox.showerror("Banned","You are banned and cannot post.")
            return
        text = post_entry.get().strip()
        if not text and not image_path_var[0] and not video_path_var[0]:
            messagebox.showwarning("Empty Post","Please write a message or attach media.")
            return
        save_post(USERNAME, text, image_path_var[0], video_path_var[0])
        post_entry.delete(0,"end")
        image_path_var[0] = ""; video_path_var[0] = ""
        load_feed_ui()
        messagebox.showinfo("Posted","Your post is live on the feed.")

    btn_frame = tk.Frame(feed_frame, bg=panel); btn_frame.pack(pady=6)
    tk.Button(btn_frame, text="Add Image", command=select_image, bg=card, fg=txt).pack(side="left", padx=6)
    tk.Button(btn_frame, text="Add Video", command=select_video, bg=card, fg=txt).pack(side="left", padx=6)
    tk.Button(btn_frame, text="Post", command=post_feed, bg="#43b581", fg="white").pack(side="left", padx=6)
    load_feed_ui()
    content_frames["Feed"] = feed_frame

    # ---------------- Admin Tab ----------------
    admin_frame = tk.Frame(main_area, bg=panel)
    tk.Label(admin_frame, text="🔒 Admin Panel", font=("Helvetica", 20, "bold"), fg=txt, bg=panel).pack(pady=10)
    reports_listbox = tk.Listbox(admin_frame, bg=card, fg=txt, width=120, height=12)
    reports_listbox.pack(pady=6, padx=6, fill="both", expand=True)
    def load_reports_ui():
        reports_listbox.delete(0,"end")
        reports = load_reports()
        for i, r in enumerate(reports):
            ts = datetime.fromtimestamp(r["ts"]).strftime("%Y-%m-%d %H:%M")
            postinfo = f" (post idx: {r.get('post_index')})" if r.get("post_index") is not None else ""
            reports_listbox.insert("end", f"{i}: {r['reporter']} → {r['target']}{postinfo} — {r['reason']} @ {ts}")
    def admin_ban_2_days():
        sel = reports_listbox.curselection()
        if not sel: messagebox.showwarning("Select Report","Select a report first."); return
        idx = sel[0]; reports = load_reports()
        if idx >= len(reports): return
        report = reports[idx]; target = report["target"]
        ban_user(target, days=2, reason=f"Admin ban from report idx {idx}")
        messagebox.showinfo("Banned", f"{target} banned for 2 days.")
        load_reports_ui()
    def admin_ban_permanent():
        sel = reports_listbox.curselection()
        if not sel: messagebox.showwarning("Select Report","Select a report first."); return
        idx = sel[0]; reports = load_reports()
        if idx >= len(reports): return
        target = reports[idx]["target"]
        ban_user(target, days=None, reason=f"Admin permanent ban from report idx {idx}")
        messagebox.showinfo("Banned", f"{target} permanently banned.")
        load_reports_ui()
    def admin_unban():
        t = simpledialog.askstring("Unban", "Enter username to unban:")
        if not t: return
        unban_user(t); messagebox.showinfo("Unban","User unbanned.")
    def admin_dismiss_report():
        sel = reports_listbox.curselection()
        if not sel: messagebox.showwarning("Select Report","Select a report first."); return
        idx = sel[0]; reports = load_reports()
        if 0 <= idx < len(reports):
            reports.pop(idx); save_reports(reports); load_reports_ui()
    def admin_delete_user_posts():
        sel = reports_listbox.curselection()
        if not sel: messagebox.showwarning("Select Report","Select a report first."); return
        idx = sel[0]; reports = load_reports()
        target = reports[idx]["target"]
        if messagebox.askyesno("Delete Posts", f"Delete all posts of {target}?"):
            delete_all_posts_of_user(target); messagebox.showinfo("Deleted", f"All posts by {target} deleted."); load_feed_ui()
    def admin_export_logs():
        data = {
            "reports": load_reports(),
            "bans": load_bans(),
            "reactions": load_reactions(),
            "comments": load_comments()
        }
        ts = int(time.time())
        path = f"export_syncup_{ts}.json"
        save_json(path, data)
        messagebox.showinfo("Exported", f"Exported logs to {path}")
    def admin_promote():
        t = simpledialog.askstring("Promote", "Enter username to promote to admin:")
        if not t: return
        promote_to_admin(t); messagebox.showinfo("Promoted", f"{t} is now admin.")
    def admin_demote():
        t = simpledialog.askstring("Demote", "Enter username to demote from admin:")
        if not t: return
        demote_admin(t); messagebox.showinfo("Demoted", f"{t} removed from admins.")
    admin_btns = tk.Frame(admin_frame, bg=panel); admin_btns.pack(pady=6)
    tk.Button(admin_btns, text="Ban 2 Days", command=admin_ban_2_days, bg=card, fg=txt).pack(side="left", padx=6)
    tk.Button(admin_btns, text="Ban Permanent", command=admin_ban_permanent, bg="#e53935", fg="white").pack(side="left", padx=6)
    tk.Button(admin_btns, text="Unban", command=admin_unban, bg=card, fg=txt).pack(side="left", padx=6)
    tk.Button(admin_btns, text="Dismiss", command=admin_dismiss_report, bg=card, fg=txt).pack(side="left", padx=6)
    tk.Button(admin_btns, text="Delete User Posts", command=admin_delete_user_posts, bg=card, fg=txt).pack(side="left", padx=6)
    tk.Button(admin_btns, text="Export Logs", command=admin_export_logs, bg=card, fg=txt).pack(side="left", padx=6)
    tk.Button(admin_btns, text="Promote Admin", command=admin_promote, bg=card, fg=txt).pack(side="left", padx=6)
    tk.Button(admin_btns, text="Demote Admin", command=admin_demote, bg=card, fg=txt).pack(side="left", padx=6)
    load_reports_ui()
    content_frames["Admin"] = admin_frame

    # ---------------- Settings Tab ----------------
    settings_frame = tk.Frame(main_area, bg=panel)
    tk.Label(settings_frame, text="⚙ Settings & Notifications", font=("Helvetica", 20, "bold"), fg=txt, bg=panel).pack(pady=10)
    ban_info_lbl = tk.Label(settings_frame, text="", bg=panel, fg=txt); ban_info_lbl.pack(pady=6)
    def refresh_ban_info():
        banned, until = is_banned(USERNAME)
        if banned:
            if until == "permanent": ban_info_lbl.config(text="You are permanently banned.")
            else:
                dt = datetime.fromtimestamp(until).strftime("%Y-%m-%d %H:%M:%S") if until else "unknown"
                ban_info_lbl.config(text=f"Banned until: {dt}")
        else:
            ban_info_lbl.config(text="You are not banned.")
    tk.Button(settings_frame, text="Refresh Ban Info", command=refresh_ban_info, bg=card, fg=txt).pack(pady=6)

    # theme toggle
    def toggle_theme():
        s = load_settings()
        s["theme"] = "light" if s.get("theme","dark")=="dark" else "dark"
        save_settings(s)
        messagebox.showinfo("Theme", "Theme changed. Restart app to apply.")
    tk.Button(settings_frame, text="Toggle Light/Dark Theme", command=toggle_theme, bg=card, fg=txt).pack(pady=6)
# ... your code above here ...

    # ---------------- Settings Tab ----------------
    settings_frame = tk.Frame(main_area, bg=panel)
    tk.Label(settings_frame, text="⚙ Settings & Notifications", font=("Helvetica", 20, "bold"), fg=txt, bg=panel).pack(pady=10)
    ban_info_lbl = tk.Label(settings_frame, text="", bg=panel, fg=txt); ban_info_lbl.pack(pady=6)
    def refresh_ban_info():
        banned, until = is_banned(USERNAME)
        if banned:
            if until == "permanent": ban_info_lbl.config(text="You are permanently banned.")
            else:
                dt = datetime.fromtimestamp(until).strftime("%Y-%m-%d %H:%M:%S") if until else "unknown"
                ban_info_lbl.config(text=f"Banned until: {dt}")
        else:
            ban_info_lbl.config(text="You are not banned.")
    tk.Button(settings_frame, text="Refresh Ban Info", command=refresh_ban_info, bg=card, fg=txt).pack(pady=6)


  # ---------------- CHANGE PASSWORD FEATURE -------------------
    def change_password_dialog():
        dialog = tk.Toplevel(root)
        dialog.title("Change Password")
        dialog.geometry("340x230")
        dialog.configure(bg=panel)
        tk.Label(dialog, text="Change Password", font=("Helvetica", 15, "bold"), bg=panel, fg=txt).pack(pady=(18, 10))
        tk.Label(dialog, text="Current Password", bg=panel, fg=txt).pack()
        old_pw = tk.Entry(dialog, show="*", width=25, font=("Helvetica", 12), bg=card, fg=txt)
        old_pw.pack(pady=2)
        tk.Label(dialog, text="New Password", bg=panel, fg=txt).pack()
        new_pw = tk.Entry(dialog, show="*", width=25, font=("Helvetica", 12), bg=card, fg=txt)
        new_pw.pack(pady=2)
        tk.Label(dialog, text="Repeat New Password", bg=panel, fg=txt).pack()
        new_pw2 = tk.Entry(dialog, show="*", width=25, font=("Helvetica", 12), bg=card, fg=txt)
        new_pw2.pack(pady=2)
        msg = tk.Label(dialog, text="", bg=panel, fg="#e74c3c", font=("Helvetica",10)); msg.pack(pady=7)

        def do_change_pw():
            users = load_users()
            old = old_pw.get()
            new = new_pw.get()
            new2 = new_pw2.get()
            if USERNAME not in users:
                msg.config(text="Error: User not found.")
                return
            if old != users[USERNAME]["password"]:
                msg.config(text="❌ Current password is incorrect.")
                return
            if len(new) < 6:
                msg.config(text="❌ New password too short (min 6 chars).")
                return
            if new != new2:
                msg.config(text="❌ New passwords do not match.")
                return
            if old == new:
                msg.config(text="❌ New password must be different.")
                return
            # Update user password, preserve avatar field
            users[USERNAME]["password"] = new
            save_user(USERNAME, new, users[USERNAME]["avatar"])
            add_notification(USERNAME, "Your password was changed.")
            msg.config(fg="#2ecc71", text="✔ Password changed!")
            dialog.after(1100, dialog.destroy)

        tk.Button(dialog, text="Change Password", command=do_change_pw, bg="#43b581", fg="white", font=("Helvetica",11)).pack(pady=10)

    tk.Button(settings_frame, text="Change Password", command=change_password_dialog, bg=card, fg=txt).pack(pady=8)
    # --------------------------------------------------------------

    # theme toggle
    def toggle_theme():
        s = load_settings()
        s["theme"] = "light" if s.get("theme","dark")=="dark" else "dark"
        save_settings(s)
        messagebox.showinfo("Theme", "Theme changed. Restart app to apply.")
    tk.Button(settings_frame, text="Toggle Light/Dark Theme", command=toggle_theme, bg=card, fg=txt).pack(pady=6)

    # notifications
    notif_box = tk.Listbox(settings_frame, bg=card, fg=txt, width=80, height=8)
    notif_box.pack(pady=6)
    def load_notifs():
        notif_box.delete(0,"end")
        nots = get_user_notifications(USERNAME)
        for n in nots:
            ts = datetime.fromtimestamp(n["ts"]).strftime("%Y-%m-%d %H:%M")
            seen = "✓" if n.get("read") else "•"
            notif_box.insert("end", f"{seen} {n['text']} @ {ts}")
    tk.Button(settings_frame, text="Load Notifications", command=load_notifs, bg=card, fg=txt).pack(pady=4)
    tk.Button(settings_frame, text="Mark All Read", command=lambda: (mark_notifications_read(USERNAME), load_notifs()), bg=card, fg=txt).pack(pady=4)
    # xp display
    def show_xp():
        xp = load_xp().get(USERNAME, 0)
        messagebox.showinfo("XP", f"You have {xp} XP.")
    tk.Button(settings_frame, text="Show XP", command=show_xp, bg=card, fg=txt).pack(pady=6)
    content_frames["Settings"] = settings_frame

    # default
    switch_tab("YouTube")

    def on_close():
        remove_online(USERNAME)
        clear_session()
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()

    login_screen()
    # notifications
    notif_box = tk.Listbox(settings_frame, bg=card, fg=txt, width=80, height=8)
    notif_box.pack(pady=6)
    def load_notifs():
        notif_box.delete(0,"end")
        nots = get_user_notifications(USERNAME)
        for n in nots:
            ts = datetime.fromtimestamp(n["ts"]).strftime("%Y-%m-%d %H:%M")
            seen = "✓" if n.get("read") else "•"
            notif_box.insert("end", f"{seen} {n['text']} @ {ts}")
    tk.Button(settings_frame, text="Load Notifications", command=load_notifs, bg=card, fg=txt).pack(pady=4)
    tk.Button(settings_frame, text="Mark All Read", command=lambda: (mark_notifications_read(USERNAME), load_notifs()), bg=card, fg=txt).pack(pady=4)
    # xp display
    def show_xp():
        xp = load_xp().get(USERNAME, 0)
        messagebox.showinfo("XP", f"You have {xp} XP.")
    tk.Button(settings_frame, text="Show XP", command=show_xp, bg=card, fg=txt).pack(pady=6)
    content_frames["Settings"] = settings_frame

    # default
    switch_tab("YouTube")

    def on_close():
        remove_online(USERNAME)
        clear_session()
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()

# ---------- Start ----------
ensure_admin_exists()
last_user = load_session()
if last_user:
    _ = is_banned(last_user)
    add_online(last_user)
    open_main_app(last_user)
else:
    login_screen()
