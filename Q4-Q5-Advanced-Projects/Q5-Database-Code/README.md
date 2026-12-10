# Q5 – Advanced Database Project: PromptCraft

**Source Repository:** https://github.com/varshith125/promptcraft.git

---

## 1. Database Project Overview

**PromptCraft** is a full-stack AI prompt workspace and conversation library backed by **PostgreSQL 17** and **Django 5 / Django REST Framework**.

Its database layer stores user accounts, multi-turn AI conversations, individual prompt/response pairs, uploaded file attachments (both extracted text and binary images), custom prompt categories, JWT refresh-token blacklists, and a **per-user SHA-256 hash-chained audit log** that detects out-of-band tampering (direct SQL edits, insertions, or deletions made outside the Django application).

---

## 2. Purpose and Main Functionality

PromptCraft was built to persist and organize AI interactions securely per user while proving database history integrity:

- **Multi-Turn Conversations & Prompt History:** Groups individual prompt/answer turns (`chat_history`) under parent `conversation` threads so users can reopen previous chats with full context.
- **Persistent File & Image Storage:** Extracts text from uploaded documents (PDF, Word, code, CSV, JSON, plain text) and stores image bytes in the `attachment` table, linking them to conversations for future follow-up turns.
- **Category Organization:** Allows users to create named categories (`add_categories`) and save curated prompt/response snippets into categories (`category`).
- **Tamper-Evident Audit Chain:** Automatically appends a cryptographically linked `audit_log` row on every `create`, `update`, and `delete` of `chat_history` via Django signals, and provides an integrity verification endpoint (`/api/v7/audit/verify/`) that recomputes hashes across the entire chain and compares them against live `chat_history` rows.
- **Strict Per-User Isolation & Token Lifecycle:** Every query filters by `request.user`, JWT refresh tokens rotate and blacklist on logout (`rest_framework_simplejwt.token_blacklist`), and an orphaned-attachment cleanup command purges unlinked uploads.

---

## 3. Database Technology Used

| Component | Technology / Package | Purpose |
|---|---|---|
| **Relational Database** | PostgreSQL 17 (`postgres:17-alpine` in Docker) | Primary ACID data store (SQLite is explicitly disallowed in `settings.py`) |
| **ORM & Migrations** | Django `5.2.3` (`django.db.models`, migrations `0001`–`0006`) | Schema management, relational queries, signals, transactions, row locking |
| **PostgreSQL Driver** | `psycopg[binary]>=3.2.10` | Python PostgreSQL adapter |
| **Connection Configuration** | `dj-database-url==2.2.0` | Parses `DATABASE_URL` with connection pooling (`conn_max_age=600`, `conn_health_checks=True`) |
| **Database Admin UI** | pgAdmin 4 (`dpage/pgadmin4:latest` in Docker) + Django Admin | Visual table inspection on `http://localhost:5050` and read-only `AuditLogAdmin` |
| **API & Auth Layer** | Django REST Framework `3.16.1`, `djangorestframework-simplejwt==5.3.1` | REST serialization, JWT rotation, and PostgreSQL-backed token blacklisting |

---

## 4. Database Architecture

- **PostgreSQL-Only Enforcement:** `BACKEND/backend/settings.py` reads `DATABASE_URL` from environment variables (or `BACKEND/.env`) and raises `ImproperlyConfigured` if `DATABASE_URL` is missing or does not start with `postgres://` or `postgresql://`.
- **Containerized Local Topology (`docker-compose.yml`):**
  - Service `db` (`postgres:17-alpine`) binds strictly to `127.0.0.1:5432`, persists data in named volume `pgdata`, and exposes a `pg_isready` health check.
  - Service `pgadmin` (`dpage/pgadmin4:latest`) waits for `db` health, configures `/var/lib/pgadmin/pgpass` and `pgadmin/servers.json`, and serves the DB viewer on `http://127.0.0.1:5050`.
- **Application-Managed Integrity Layer:**
  - `server/signals.py` attaches `post_save`, `post_delete`, and `pre_delete` handlers to `ChatHistory` and `User`.
  - `server/services/audit.py` serializes per-user sequence generation with `SELECT ... FOR UPDATE` inside `transaction.atomic()`, linking each `AuditLog` entry to the previous hash (`GENESIS_HASH = "0" * 64` for `seq = 1`).
  - `server/admin.py` registers `AuditLog` with `has_add_permission`, `has_change_permission`, and `has_delete_permission` all returning `False` so admins cannot alter the audit trail.

---

## 5. Database Schema and Tables

All application tables are defined in `BACKEND/server/models.py` (with explicit `db_table` names) alongside Django's built-in `auth_user` and SimpleJWT's `token_blacklist_*` tables:

| Table (`db_table`) | Columns & Types | Purpose |
|---|---|---|
| `auth_user` (Django built-in) | `id` (PK), `username`, `email`, `password` (hashed), `first_name`, `last_name`, `date_joined`, etc. | User accounts, authentication, and ownership root for all tables |
| `conversation` | `id` (`BigAutoField` PK), `user_id` (FK → `auth_user`), `title` (`varchar(200)`), `created_at` (`timestamptz`), `updated_at` (`timestamptz`) | Groups multi-turn chats and their attached files; ordered by `-updated_at` |
| `chat_history` | `id` (`BigAutoField` PK), `user_id` (nullable FK → `auth_user`), `conversation_id` (nullable FK → `conversation`), `prompt` (`text`), `response` (`text`), `model` (`varchar(64)`), `attachments` (`jsonb`, default `[]`), `timestamp` (`timestamptz`) | Stores each prompt/response turn, model ID, and JSON summary of attached files |
| `attachment` | `id` (`BigAutoField` PK), `user_id` (FK → `auth_user`), `conversation_id` (nullable FK → `conversation`), `name` (`varchar(300)`), `kind` (`varchar(10)`: `text`/`image`), `language` (`varchar(30)`), `mime` (`varchar(100)`), `size` (`int >= 0`), `chars` (`int >= 0`), `truncated` (`bool`), `text` (`text`), `data` (`bytea` nullable), `created_at` (`timestamptz`) | Stores extracted text for documents/code or raw binary bytes for images |
| `add_categories` | `id` (`BigAutoField` PK), `user_id` (nullable FK → `auth_user`), `category_name` (`varchar(50)` nullable), `timestamp` (`timestamptz`) | User-defined category names |
| `category` | `id` (`BigAutoField` PK), `user_id` (nullable FK → `auth_user`), `category` (`text`), `prompt` (`text`), `response` (`text`), `timestamp` (`timestamptz`) | Saved prompt/response items tagged under a category name |
| `audit_log` | `id` (`BigAutoField` PK), `user_id` (FK → `auth_user`), `seq` (`int >= 0`), `action` (`varchar(10)`: `create`/`update`/`delete`), `chat_id` (`bigint` nullable), `content_hash` (`varchar(64)`), `prev_hash` (`varchar(64)`), `hash` (`varchar(64)` UNIQUE), `timestamp` (`timestamptz`) | Append-only per-user SHA-256 hash chain recording every change to `chat_history` |

### Schema Evolution (`BACKEND/server/migrations/`)

1. `0001_initial`: Created `category` and `chat_history`.
2. `0002_add_categories`: Added `add_categories`.
3. `0003_chathistory_model`: Added `model` column to `chat_history`.
4. `0004_audit_log`: Created `audit_log` with `(user, seq)` unique constraint and ran `backfill_existing_chats` (`RunPython`) to hash-chain all pre-existing `chat_history` rows.
5. `0005_chathistory_attachments`: Added `attachments` (`JSONField`) to `chat_history`.
6. `0006_conversations_and_attachments`: Created `conversation` and `attachment`, and added `conversation_id` FK to `chat_history`.

---

## 6. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    AUTH_USER {
        bigint id PK
        varchar username UK
        varchar email
        varchar password
        timestamptz date_joined
    }

    CONVERSATION {
        bigint id PK
        bigint user_id FK
        varchar title
        timestamptz created_at
        timestamptz updated_at
    }

    CHAT_HISTORY {
        bigint id PK
        bigint user_id FK
        bigint conversation_id FK
        text prompt
        text response
        varchar model
        jsonb attachments
        timestamptz timestamp
    }

    ATTACHMENT {
        bigint id PK
        bigint user_id FK
        bigint conversation_id FK
        varchar name
        varchar kind
        varchar language
        varchar mime
        int size
        int chars
        boolean truncated
        text text
        bytea data
        timestamptz created_at
    }

    ADD_CATEGORIES {
        bigint id PK
        bigint user_id FK
        varchar category_name
        timestamptz timestamp
    }

    CATEGORY {
        bigint id PK
        bigint user_id FK
        text category
        text prompt
        text response
        timestamptz timestamp
    }

    AUDIT_LOG {
        bigint id PK
        bigint user_id FK
        int seq
        varchar action
        bigint chat_id
        varchar content_hash
        varchar prev_hash
        varchar hash UK
        timestamptz timestamp
    }

    AUTH_USER ||--o{ CONVERSATION : "owns"
    AUTH_USER ||--o{ CHAT_HISTORY : "owns"
    AUTH_USER ||--o{ ATTACHMENT : "uploads"
    AUTH_USER ||--o{ ADD_CATEGORIES : "defines"
    AUTH_USER ||--o{ CATEGORY : "saves"
    AUTH_USER ||--o{ AUDIT_LOG : "has chain"
    CONVERSATION ||--o{ CHAT_HISTORY : "contains turns"
    CONVERSATION ||--o{ ATTACHMENT : "keeps files"
    CHAT_HISTORY ..o{ AUDIT_LOG : "chat_id ref (no FK)"
```

---

## 7. Primary Keys, Foreign Keys, Constraints, and Indexes

- **Primary Keys:** All tables use PostgreSQL `BigAutoField` (`bigint` auto-incrementing IDs) via `DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'`.
- **Foreign Keys & Cascading Deletes:**
  - Every domain table references `auth_user` with `on_delete=models.CASCADE`. Deleting a user cascades through conversations, chats, attachments, categories, and audit logs.
  - `chat_history.conversation` and `attachment.conversation` use nullable FKs with `on_delete=models.CASCADE`: deleting a `Conversation` automatically cleans up all its turns and stored attachments, while older standalone `ChatHistory` rows and freshly uploaded pre-send `Attachment` rows can have `conversation_id = NULL`.
- **Intentional Non-Foreign Key (`audit_log.chat_id`):** `chat_id` is stored as a `BigIntegerField(null=True, blank=True)` rather than a foreign key so that when a `ChatHistory` row is deleted, its `"delete"` audit entry (and prior `"create"`/`"update"` entries) persist in `audit_log` without violating referential integrity.
- **Unique Constraints & Indexes:**
  - `audit_log.hash` has `unique=True` (PostgreSQL unique index across all global audit hashes).
  - `audit_log` enforces `UniqueConstraint(fields=["user", "seq"], name="audit_log_unique_user_seq")`, guaranteeing strictly sequential, non-colliding sequence numbers per user.
  - PostgreSQL / Django automatically creates B-tree indexes on all primary keys, foreign key columns (`user_id`, `conversation_id`), and unique fields.

---

## 8. CRUD Operations and Important SQL Queries

PromptCraft executes its CRUD operations through Django's ORM (with parameterized SQL) and uses raw SQL in tests to verify tampering detection:

- **Create:**
  - `Conversation.objects.create(user=request.user, title=title)` (`POST /api/v7/conversations/`)
  - `Attachment.objects.create(user=request.user, **info)` (`POST /api/v7/files/extract/`)
  - `serializer.save(user=request.user)` on `ChatHistory` (`POST /api/v7/chat-history/`), which triggers `signals.log_chat_saved` → `audit.append()`
  - `AddCategories` (`POST /api/v7/Add-category/`) and `Category` (`POST /api/v7/category/`)
- **Read:**
  - `ChatHistory.objects.filter(user=request.user).order_by("-timestamp")` (`GET /api/v7/chat-history/user/`)
  - `get_object_or_404(Conversation, pk=pk, user=request.user)` with `conversation.turns.order_by("timestamp", "id")` and `conversation.files.order_by("id")` (`GET /api/v7/conversations/<id>/`)
  - `Category.objects.filter(user=request.user, category__iexact=category_name).order_by("-timestamp")` (case-insensitive category lookup)
  - `AuditLog.objects.filter(user=user).order_by("seq")` inside `audit.verify(user)` (`GET /api/v7/audit/verify/`)
- **Update:**
  - Linking uploaded attachments to a conversation on message save:
    `Attachment.objects.filter(user=request.user, id__in=ids, conversation__isnull=True).update(conversation=chat.conversation)`
  - Updating a chat's selected answer when comparing models (`PATCH /api/v7/chat-history/<id>/`), triggering an `"update"` audit entry.
- **Delete:**
  - Deleting a chat (`DELETE /api/v7/chat-history/<id>/`) logs a `"delete"` audit entry; deleting a conversation (`DELETE /api/v7/conversations/<id>/`) cascades to turns and files.
  - Scheduled orphan cleanup (`python manage.py cleanup_attachments`):
    `Attachment.objects.filter(conversation__isnull=True, created_at__lt=cutoff).delete()`
- **Concurrency Locking Query (`services/audit.py`):**
  ```python
  with transaction.atomic():
      get_user_model().objects.select_for_update().filter(pk=user_id).first()
      last = AuditLog.objects.filter(user_id=user_id).order_by("-seq").first()
      ...
  ```
  Acquires a PostgreSQL row-level `SELECT ... FOR UPDATE` lock on the user's `auth_user` row so concurrent requests for the same user cannot compute duplicate `seq` or `prev_hash` values.

---

## 9. Database Connection and Application Integration

- **Connection Pooling:** `dj_database_url.parse(DATABASE_URL, conn_max_age=600, conn_health_checks=True)` reuses PostgreSQL connections for up to 10 minutes and verifies connection health before queries.
- **Automatic Signal Integration (`server/signals.py`):**
  - `post_save` on `ChatHistory` computes `content_hash = SHA-256(prompt, response, model)` and appends a `"create"` or `"update"` `AuditLog` entry.
  - `post_delete` on `ChatHistory` appends a `"delete"` entry—unless `user_id` is currently being deleted via `User.delete()`, which is tracked by `pre_delete` + `transaction.on_commit()` in thread-local storage so cascading account deletion does not fail or create orphan logs.
- **Verification Engine (`audit.verify(user)`):** Recomputes every `entry_hash` from `seq = 1` (`GENESIS_HASH` = 64 zeros) forward and cross-checks `chat_content_hash` for every `ChatHistory` row owned by the user.

---

## 10. Data Flow Diagram

```mermaid
flowchart TD
    CLIENT["React Frontend<br/>(CLIENT/src/pages/dashboard/)"]
    API["Django REST Views<br/>(files.py, conversations.py, chat.py, audit.py)"]
    SIG["Django Signals<br/>(server/signals.py)"]
    AUD["Audit Service<br/>(server/services/audit.py)"]
    PG[("PostgreSQL 17<br/>promptcraft DB")]

    CLIENT -->|"1. POST /files/extract/ (JWT)"| API
    API -->|"INSERT attachment (conversation_id=NULL)"| PG

    CLIENT -->|"2. POST /conversations/ & POST /chat-history/"| API
    API -->|"INSERT conversation & chat_history"| PG
    API -->|"UPDATE attachment SET conversation_id=..."| PG
    PG -->|"post_save signal"| SIG
    SIG -->|"transaction.atomic + SELECT FOR UPDATE"| AUD
    AUD -->|"Compute SHA-256 chain & INSERT audit_log"| PG

    CLIENT -->|"3. GET /audit/verify/"| API
    API -->|"CALL audit.verify(user)"| AUD
    AUD -->|"SELECT audit_log ORDER BY seq & SELECT chat_history"| PG
    AUD -->|"Return valid: true/false + problems[]"| API
    API -->|"JSON integrity report"| CLIENT
```

---

## 11. Sample Input and Output

### Creating a Conversation and Saving a Chat Turn

**Input (`POST /api/v7/chat-history/`):**
```json
{
  "conversation": 1,
  "prompt": "What is Django?",
  "response": "A high-level Python web framework.",
  "model": "gemini-2.5-flash",
  "attachments": [
    { "id": 4, "name": "notes.md", "kind": "text", "chars": 320 }
  ]
}
```

**Output (`201 Created`):**
```json
{
  "id": 12,
  "user": 1,
  "conversation": 1,
  "prompt": "What is Django?",
  "response": "A high-level Python web framework.",
  "model": "gemini-2.5-flash",
  "attachments": [
    { "id": 4, "name": "notes.md", "kind": "text", "chars": 320 }
  ],
  "timestamp": "2026-12-02T08:20:00Z"
}
```

### Audit Chain Verification (`GET /api/v7/audit/verify/`)

**Valid chain output:**
```json
{
  "valid": true,
  "entries": 4,
  "chats": 1,
  "latest_hash": "e5f6...",
  "problems": [],
  "checked_at": "2026-12-02T08:25:00+00:00"
}
```

**Output when `chat_history` was modified directly via SQL (`UPDATE chat_history SET response = 'hacked' WHERE id = 12`):**
```json
{
  "valid": false,
  "entries": 4,
  "chats": 1,
  "latest_hash": "e5f6...",
  "problems": [
    "Chat #12 was changed outside the app."
  ],
  "checked_at": "2026-12-02T08:26:00+00:00"
}
```

---

## 12. Installation and Execution Instructions

Requires **Docker Desktop**, **Python 3.12+**, and **Node 20+**.

```powershell
git clone https://github.com/varshith125/promptcraft.git
cd promptcraft

# 1. Configure environment files (do not commit .env files)
Copy-Item .env.example .env
Copy-Item BACKEND\.env.example BACKEND\.env
Copy-Item CLIENT\.env.example CLIENT\.env
# Edit .env (set POSTGRES_PASSWORD) and BACKEND\.env (matching DATABASE_URL + SECRET_KEY)

# 2. Start PostgreSQL 17 and pgAdmin containers
docker compose up -d

# 3. Install backend dependencies, run migrations, and start Django API
cd BACKEND
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver          # http://127.0.0.1:8000

# 4. (Optional) Clean up unlinked attachments older than 24 hours
python manage.py cleanup_attachments --hours 24

# 5. In a new terminal, start the frontend
cd ..\CLIENT
npm install
npm run dev                         # http://localhost:5173
```

- **Database Viewer (pgAdmin):** Open `http://localhost:5050` (auto-configured via `pgadmin/servers.json` and `pgpass`).
- **Django Admin:** Open `http://127.0.0.1:8000/admin` (`AuditLogAdmin` is read-only).

---

## 13. Data Validation, Transactions, and Error Handling

- **Serializer & Ownership Validation (`serializers.py`, `views/ai.py`):**
  - `ChatHistorySerializer.validate_conversation()` prevents linking a chat turn to another user's conversation.
  - `ChatHistorySerializer.validate_attachments()` caps attachment summaries at 200 items and sanitizes `name`, `kind`, `chars`, and `id`.
  - `RegisterSerializer` enforces Django's four `AUTH_PASSWORD_VALIDATORS` and hashes passwords with `User.objects.create_user()`.
  - `views/ai.py` enforces prompt bounds (`MAX_PROMPT_CHARS = 20_000`), attachment count/ID ownership (`MAX_ATTACHMENTS = 200`), and conversation history trimming (`MAX_HISTORY_TURNS = 40`, `MAX_HISTORY_CHARS = 120_000`).
  - `views/files.py` caps uploads at 50 files per request and 10 MB per file, skipping dependency/build folders.
- **Transactions & Concurrency Control:**
  - `audit.append()` runs inside `with transaction.atomic():` and acquires `select_for_update()` on the `User` row before reading the latest `AuditLog.seq` and `prev_hash`, preventing race conditions when two saves happen simultaneously.
  - `mark_user_deleting` uses `transaction.on_commit()` to clear thread-local deletion state only after the database transaction commits.
- **Error Handling & Startup Guards:**
  - `settings.py` validates `DATABASE_URL` at startup and refuses to run in production (`DEBUG=False`) with the default `SECRET_KEY`.
  - All detail endpoints scope querysets to `request.user` (`get_object_or_404(..., user=request.user)`), returning `404` when a user requests another user's record.

---

## 14. Testing Information

*(Note: Tests in `promptcraft` were inspected in the cloned repository; they were not executed locally in this documentation task because a live PostgreSQL instance and Python virtual environment for PromptCraft were not running in this workspace.)*

- **Backend Test Suite (`BACKEND/server/tests/`):** Contains 6 test files with **82 `def test_` functions** (`test_ai.py`: 17, `test_audit.py`: 9, `test_auth.py`: 21, `test_chat.py`: 12, `test_files.py`: 15, `test_router.py`: 8), where external AI providers and Google token verification are mocked.
- **Database & Tamper-Detection Coverage (`test_audit.py`, `test_chat.py`):**
  - `HashChainAuditTests` verifies genesis linking (`GENESIS_HASH`), valid multi-operation chains (`create`, `update`, `delete`), per-user chain isolation, cascading user deletion, and authentication requirements.
  - Specifically tests direct database tampering by executing raw SQL (`connection.cursor()`) to `UPDATE chat_history`, `DELETE FROM chat_history`, `UPDATE audit_log`, and `DELETE FROM audit_log`, asserting that `GET /api/v7/audit/verify/` detects every case.
- **Command to Run Verification Locally (with PostgreSQL running and `DATABASE_URL` set):**
  ```powershell
  cd BACKEND
  python manage.py test server
  ```
- **Repository-Reported Count:** PromptCraft's repository `README.md` notes `94` tests passing (including subtests/test methods across `server`) alongside `npm run lint && npm run build` on the frontend.

---

## 15. Future Improvements

- Add database-level PostgreSQL `REVOKE UPDATE, DELETE` permissions or triggers on `audit_log` for the application DB role to prevent accidental modification even by privileged app queries (while still retaining hash verification).
- Add composite B-tree indexes such as `(user_id, timestamp)` on `chat_history` and `(conversation_id, created_at)` on `attachment` if table sizes grow significantly.
- Externalize `Attachment.data` binary image storage to S3-compatible object storage for large multi-user deployments to reduce PostgreSQL `bytea` storage growth.
- Add pagination to `GET /api/v7/chat-history/user/` and `GET /api/v7/get_categories/` for users with large prompt libraries.
