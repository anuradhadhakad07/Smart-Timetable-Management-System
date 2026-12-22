# University Timetable Management & Automatic Timetable Generator System

An institutional academic management, analytics, and constraint-based timetable generation platform built with React 19, TypeScript, Tailwind CSS, Express.js, Prisma (SQLite), and Google OR-Tools CP-SAT.

## Key Capabilities

- **Automatic Timetable Generator (OR-Tools CP-SAT)**:
  - **Standard 7-Step Wizard**: Pre-solve data validation, hard constraints (zero section/faculty/room clashes, capacity & lab matching, faculty/room availability, break/holiday protection, consecutive lab blocks, daily/weekly limits), and soft optimization.
  - **Multiple Timetable Generation**: Generate up to 3 genuinely distinct feasible timetables with side-by-side metrics (Workload Balance, Student Gaps, Room Utilization, Preferred Slots).
  - **Smart Rescheduling**: Lock selected timetable entries and regenerate only unlocked/affected lectures while minimizing schedule churn.
  - **What-If Analysis**: Temporarily simulate faculty absences, room unavailability, holidays, student strength changes, and extra classes without modifying published schedules until confirmed.
- **Interactive Timetable Editor**: Weekly grid (Mon–Sat) with Section/Faculty/Room views, drag-and-drop movement, live constraint validation, Undo (`Ctrl + Z`), Version History & Restore, side-by-side Timetable Comparison, Draft/Review/Publish workflow, Fullscreen, and Print.
- **Smart Faculty Substitution**: Mark faculty absent for a date and get ranked conflict-free replacement suggestions based on subject eligibility, department, availability, and workload.
- **Analytics & Resource Finders**: Faculty daily/weekly workload analytics, Room utilization Day × Period heatmap, Weekly lecture distribution, Free Classroom Finder, Available Faculty Finder, and Department-wise analytics.
- **Excel & CSV Bulk Import**: Upload `.xlsx` or `.csv` files with row-level preview and validation before committing Subjects, Rooms, or Faculty.
- **Reports, Notifications & UX**: Landscape PDF, Excel (`.xlsx`), and CSV exports, In-app Notification Center, Activity Audit Log, Light & Dark modes, and `Ctrl + K` Global Search.

## Setup Instructions (Windows, macOS & Linux)

1. Open a terminal inside `timetable-system`:
   ```bash
   cd timetable-system
   ```
2. Ensure Python 3.11+ is available and install solver dependencies into `.venv`:
   ```bash
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r solver/requirements.txt
   ```
   *(Or run `npm run setup` to install Node dependencies, Prisma schema, and seed data.)*
3. Start both backend (`http://localhost:4000`) and frontend (`http://localhost:5173`) with a single command:
   ```bash
   npm start
   ```
4. Open `http://localhost:5173` in your browser.

## Demo Login Credentials (Development Mode)

- **Super Admin**: `admin@college.edu` / `admin123`
- **Faculty**: `rahul@college.edu` / `faculty123`
- **Student (CSE-3A)**: `student@college.edu` / `student123`

## Testing & Build Commands

- **Backend Vitest suite**: `npm test`
- **Python OR-Tools solver suite**: `.\.venv\Scripts\python.exe -m pytest solver/test_solver.py -v`
- **Production client build**: `npm --prefix client run build`
- **Server TypeScript check**: `npx --prefix server tsc --noEmit`
