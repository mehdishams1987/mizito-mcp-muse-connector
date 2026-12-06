# mizito-mcp-muse-connector

اتصال میزیتو به Muse — تسک‌ها، پروژه‌ها، چت، نامه‌ها، یادداشت‌ها و برچسب‌های میزیتو را بخوان و بنویس.

Mizito connector for Muse — read and write Mizito tasks, projects, chat, letters, notes and labels.

> **وضعیت:** تاییدشده زنده در ۶ دسامبر ۲۰۲۶ — خواندن و نوشتن (کامنت، تکمیل، چت، نامه، یادداشت، برچسب) تست شد.
> **Status:** verified live on 2026-12-06 — reads and writes (comments, completion, chat, letters, notes, labels) tested.

جزئیات کامل در [CONNECTOR.md](CONNECTOR.md) است. Full details: [CONNECTOR.md](CONNECTOR.md).

---

## فارسی

### این چیست؟

کانکتور میزیتو برای Muse: به API داخلی وب‌اپ میزیتو (`app.mizito.ir`) وصل می‌شود. احراز هویت با هدر `x-token` است که در اتصال ثبت‌شده (`custom.mizito`) نگه داشته می‌شود و هرگز در این ریپو نیست. بیرون از Muse هم کار می‌کند: کافی است توکن را در متغیر محیطی `MIZITO_TOKEN` بگذاری (در کنسول مرورگر `office.mizito.ir` با دستور `copy(localStorage.token)` کپی می‌شود).

### ابزارها

هلپرها در `bin/` هستند و فقط با پایتون استاندارد کار می‌کنند:

**خواندن**

- `whoami.py` — اتصال را چک می‌کند.
- `dashboard.py` — شمارنده‌های داشبورد را می‌خواند.
- `list_tasks.py` — تسک‌ها را فهرست می‌کند (`--scope project --project-id <id>` برای یک پروژه؛ پیش‌فرض تسک‌های خودم).
- `get_task.py` — یک تسک را با کامنت‌هایش می‌خواند.
- `list_projects.py` — پروژه‌ها را فهرست می‌کند.
- `search_messages.py` — پیام‌های چت را جست‌وجو می‌کند.
- `read_file.py` — فایل پیوست یک تسک را دانلود می‌کند و متنش را برمی‌گرداند.

**نوشتن تسک**

- `add_comment.py` — روی تسک کامنت می‌گذارد.
- `task_write.py` — تکمیل، درصد پیشرفت، مهلت، یادآوری، بوک‌مارک، چک‌لیست، ویرایش و حذف کامنت، ویرایش تسک (عنوان، توضیح، مجری) و ساخت تسک تازه. هر نوشتن بعدش با بازخوانی تسک تایید می‌شود.
- `call.py` — فراخوانی مستقیم هر متد API (توکن تسک درون پروسه حل می‌شود و هرگز چاپ نمی‌شود).

**چت، نامه، یادداشت، برچسب**

- `chat.py` — فهرست گفت‌وگوها، خواندن تاریخچه، فرستادن پیام متنی، شروع گفت‌وگوی خصوصی، علامت خوانده‌شده، ویرایش/حذف/سنجاق/نشان پیام و مدیریت گروه.
- `inbox.py` — فهرست نامه‌ها (دریافتی/ارسالی/آرشیو)، خواندن رشته نامه، فرستادن نامه تازه، پاسخ یا ارجاع (پاراف)، آرشیو، نشان، برچسب و حذف رشته.
- `notes.py` — فهرست یادداشت‌های شخصی، ساخت، ویرایش، آرشیو، سنجاق، حذف/بازگردانی و تیک چک‌لیست.
- `labels.py` — فهرست، ساخت و مدیریت برچسب‌ها (وظیفه، نامه، یادداشت، پروژه، مشتری، معامله، پرداخت، صورتجلسه).

مثال:

```bash
python3 bin/list_tasks.py --scope project --project-id 6a551c47181f9f286c7659cf
python3 bin/get_task.py <task-id>
python3 bin/add_comment.py --task-id <task-id> --comment "متن کامنت"
python3 bin/task_write.py complete --task-id <task-id>
python3 bin/chat.py dialogs
python3 bin/inbox.py list --box inbox
python3 bin/notes.py list
python3 bin/labels.py list --kind task
```

### امنیت

- توکن (`x-token`) هرگز در کد، سند یا لاگ نوشته نمی‌شود؛ فقط از راه اتصال ثبت‌شده (یا متغیر محیطی `MIZITO_TOKEN` بیرون از Muse) خوانده می‌شود و با خطای 401 باید تازه شود.
- هر نوشتن یک تغییر واقعی است: فقط برای کاری که کاربر خواسته انجام می‌شود و نتیجه‌اش با بازخوانی تایید می‌شود.
- حذف تسک عمداً پیاده نشده است؛ حذف رشته نامه و برچسب برگشت‌ناپذیر است و تایید با موضوع/عنوان دقیق می‌خواهد.
- توکن دسترسی تسک یک JWT است که توکن نشست را در خود دارد؛ هلپرها آن را هرگز چاپ نمی‌کنند.

### منبع نام متدها

نام و شکل متدها از نقشه API سرور متن‌باز میزیتو MCP در [Erfouni/mizito-ai-connector](https://github.com/Erfouni/mizito-ai-connector) خوانده شده است؛ خود آن سرور اینجا نصب یا اجرا نشده است.

---

## English

### What is this?

A Mizito connector for Muse: it talks to Mizito's internal web-app API (`app.mizito.ir`). Authentication is the `x-token` header, stored in the registered connection (`custom.mizito`) and never in this repo. It also works outside Muse: just put the token in the `MIZITO_TOKEN` environment variable (copy it with `copy(localStorage.token)` in the `office.mizito.ir` browser console).

### Tools

Helpers live in `bin/` and use only the Python standard library:

**Reading**

- `whoami.py` — checks the connection.
- `dashboard.py` — reads dashboard counters.
- `list_tasks.py` — lists tasks (`--scope project --project-id <id>` for one project; default is my own tasks).
- `get_task.py` — reads one task with its comments.
- `list_projects.py` — lists projects.
- `search_messages.py` — searches chat messages.
- `read_file.py` — downloads a task attachment and returns its text.

**Writing tasks**

- `add_comment.py` — posts a comment on a task.
- `task_write.py` — complete, progress, deadline, snooze, bookmark, checklist, edit/delete comment, edit a task (title, notes, assignees) and create a task. Every write is verified by re-reading the task.
- `call.py` — calls any API method directly (the task token is resolved in-process and never printed).

**Chat, letters, notes, labels**

- `chat.py` — list conversations, read history, send a text message, start a private conversation, mark read, edit/delete/pin/bookmark a message and manage a group.
- `inbox.py` — list letters (inbox/outbox/archived), read a thread, send a new letter, reply or refer (پاراف) a thread, archive, bookmark, label and delete a thread.
- `notes.py` — list personal notes, create, update, archive, pin, delete/restore and tick checklist items.
- `labels.py` — list, create and manage labels (task, inbox, note, project, customer, deal, payment, minute).

Example:

```bash
python3 bin/list_tasks.py --scope project --project-id 6a551c47181f9f286c7659cf
python3 bin/get_task.py <task-id>
python3 bin/add_comment.py --task-id <task-id> --comment "comment text"
python3 bin/task_write.py complete --task-id <task-id>
python3 bin/chat.py dialogs
python3 bin/inbox.py list --box inbox
python3 bin/notes.py list
python3 bin/labels.py list --kind task
```

### Safety

- The token (`x-token`) is never written in code, docs or logs; it is only read through the registered connection (or the `MIZITO_TOKEN` environment variable outside Muse) and must be refreshed on a 401.
- Every write is a real change: do it only for an action the user asked for, and verify the re-read result before reporting success.
- Deleting a task is deliberately not implemented; deleting a letter thread or a label is irreversible and needs confirmation with its exact subject/title.
- A task access token is a JWT that embeds the session token; helpers never print it.

### Where the method names come from

Method names and shapes were read from the API map of the open-source Mizito MCP server at [Erfouni/mizito-ai-connector](https://github.com/Erfouni/mizito-ai-connector); that server itself was never installed or run here.
