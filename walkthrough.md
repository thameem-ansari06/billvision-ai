# Project Overview: Billing-System (AR_Automation)

This project is a comprehensive Billing and ERP (Enterprise Resource Planning) system designed to manage customers, products, orders, invoices, payments, and deliveries. It features a modern React-based frontend and a robust FastAPI-powered backend.

## Architecture

The project is structured as a monorepo with two main directories:
- `frontend/`: The user interface built with React, Vite, and Tailwind CSS.
- `backend/`: The API and business logic built with FastAPI, SQLAlchemy, and PostgreSQL.

---

## 📂 File Structure and Purpose

### 🌐 Frontend (`/frontend`)

| Folder/File | Purpose |
| :--- | :--- |
| `src/components/` | Reusable UI components (Modals, Drawers, Forms, etc.). Subfolders like `customer/` and `admin/` organize role-specific UI. |
| `src/context/` | React Context providers for global state management (e.g., `AuthContext`, `CartContext`). |
| `src/hooks/` | Custom React hooks for shared logic (e.g., `useApi`, `useDebounce`). |
| `src/lib/` | Utility libraries and helper functions (e.g., `utils.js` for class merging). |
| `src/App.jsx` | Main application entry point with routing (React Router). |
| `src/main.jsx` | React DOM initialization and root component mounting. |
| `vite.config.js` | Configuration for the Vite build tool and development server. |
| `tailwind.config.js` | Tailwind CSS theme and plugin configuration. |

### ⚙️ Backend (`/backend`)

| Folder/File | Purpose |
| :--- | :--- |
| `app/core/` | Core configuration like security, hashing, and application settings. |
| `app/database/` | Database connection setup and session management. |
| `app/models/` | Data definitions: `orm.py` (SQLAlchemy models), `schemas.py` (Pydantic validation), `enums.py` (Fixed value sets). |
| `app/routes/` | API endpoint definitions organized by module (e.g., `orders.py`, `payments.py`, `delivery.py`). |
| `main.py` | FastAPI application instance, middleware setup, and router inclusion. |
| `requirements.txt` | List of Python dependencies. |
| `migrate_*.py` | Various script for database migrations and data backfills. |

---

## 📦 Installed Packages

### Frontend Dependencies (`package.json`)
- **Core**: `react`, `react-dom`, `react-router-dom`.
- **Styling**: `tailwindcss`, `shadcn` (UI components), `lucide-react` (Icons).
- **State/API**: `axios` (HTTP requests), `jwt-decode` (Auth).
- **Visualization**: `recharts` (Charts/Analytics).
- **Utilities**: `date-fns` (Date handling), `react-hot-toast` (Notifications).

### Backend Dependencies (`requirements.txt`)
- **Framework**: `fastapi`, `uvicorn` (ASGI server).
- **Database**: `sqlalchemy` (ORM), `psycopg2-binary` (PostgreSQL driver).
- **Payments**: `razorpay` (Payment gateway integration).
- **Automation**: `pywhatkit` (WhatsApp automation), `pyautogui` (GUI automation).
- **AI/Agents**: `langchain`, `langgraph` (Orchestration for complex workflows).
- **Media**: `pillow` (Images), `reportlab` (PDF generation).

---

## 🚀 Future Modifications Guide

If you want to make changes in the future:
1. **Adding a New API**: Create a new file in `backend/app/routes/`, define your endpoints, and include the router in `backend/main.py`.
2. **Changing Database Schema**: Update `backend/app/models/orm.py`, then update the Pydantic schemas in `schemas.py`. You may need to run a migration script.
3. **Adding a New UI Page**: Create a component in `frontend/src/components/`, and add a new `<Route>` in `frontend/src/App.jsx`.
4. **Environment Variables**: Use `.env` in the root for secrets like database URLs and API keys.

---
