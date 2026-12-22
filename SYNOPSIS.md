# Project Synopsis

**College Timetable Management and Automatic Timetable Generator System**

Authors:
- Bhuvnesh Singh Rathod (25ENG3CAI1019)
- Ayush Panchal (25ENG3CAI1017)

---

## 1. Introduction

The College Timetable Management and Automatic Timetable Generator System is a web-based application designed to simplify and automate the process of college timetable preparation.

Creating a timetable manually is time-consuming and can result in problems such as faculty clashes, room clashes, incorrect room allocation, and uneven workload. The proposed system solves these problems by using a centralized database and a constraint-based automatic timetable generation system.

The application allows administrators to manage classes, sections, subjects, faculty, rooms, laboratories, time slots, and availability. It automatically generates an optimized timetable while ensuring that important constraints are not violated.

## 2. Problem Statement

Traditional timetable preparation is usually performed manually using spreadsheets or basic software. As the number of classes, faculty members, and rooms increases, maintaining a conflict-free timetable becomes difficult.

Common problems include:
- Faculty being assigned to two classes at the same time.
- One room being assigned to multiple classes.
- Incorrect room capacity.
- Practical subjects being assigned to unsuitable laboratories.
- Faculty availability not being considered.
- Difficulty in modifying and maintaining timetables.
- Lack of proper conflict detection.

Therefore, an automated timetable management system is required.

## 3. Objectives

- To automate college timetable generation.
- To reduce manual work and scheduling errors.
- To manage faculty, subjects, classes, and rooms from one system.
- To prevent class, faculty, and room clashes.
- To consider faculty and room availability.
- To allocate rooms according to capacity and type.
- To support practical subjects and consecutive periods.
- To provide a manual timetable editing facility.
- To provide class-wise, faculty-wise, and room-wise timetables.
- To export timetables in PDF and Excel/CSV formats.

## 4. Proposed System

The proposed system is a full-stack web application consisting of a frontend, backend, database, and timetable solver.

Administrators enter academic information such as classes, sections, faculty, subjects, rooms, and time slots. The system uses this information to generate a valid timetable automatically.

The automatic generator uses a Constraint Programming / CP-SAT approach (Google OR-Tools). It first satisfies all hard constraints and then optimizes soft constraints such as faculty preferences, workload balance, and subject distribution.

Before saving a generated timetable, the system runs a conflict detection process. If no valid timetable is possible, the system provides an understandable explanation instead of generating an incorrect timetable.

## 5. Main Modules

- **Admin & Authentication**: Secure login with role-based access for Super Admin, Admin, Faculty, and Student.
- **Academic Management**: Departments, Academic Sessions, Semesters, Classes, Sections.
- **Faculty Management**: Faculty details, subjects, workload limits, and availability.
- **Subject Management**: Subject code, type (theory/practical), periods per week, duration/block size, and room requirements.
- **Room & Laboratory Management**: Rooms, labs, capacity, equipment, room type, and availability.
- **Time Slot Management**: Working days, periods, breaks, and holidays.
- **Automatic Timetable Generator**: Generate optimized timetables using constraint programming.
- **Conflict Detection**: Detect class clashes, faculty clashes, room clashes, capacity violations, wrong room types, availability violations, and practical scheduling problems.
- **Manual Timetable Editor**: Allow administrators to move or edit timetable entries while checking conflicts in real time.
- **Reports & Export**: Class timetable, faculty timetable, room timetable, faculty workload, room utilization, PDF export, and Excel/CSV export.

## 6. Constraints

### Hard Constraints (never violated)
- No two subjects for the same class/section at the same time.
- No faculty member can teach two classes simultaneously.
- No room can be assigned to multiple classes simultaneously.
- Room capacity must be sufficient for section strength.
- Required room type must match (practicals in labs).
- Faculty availability must be respected.
- Room availability must be respected.
- Classes cannot be scheduled during breaks or holidays.
- Required weekly subject periods must be completed.
- Practical sessions requiring consecutive periods must remain consecutive and not cross a break.

### Soft Constraints (optimized)
- Faculty preferred time slots.
- Faculty workload balance.
- Subject distribution across the week.
- Student workload balance.
- Room utilization.
- Reduction of unnecessary gaps.
- Avoidance of excessive consecutive classes.

## 7. Technology Used

- **Frontend**: React.js, TypeScript, Tailwind CSS
- **Backend**: Node.js, Express.js, TypeScript
- **Database & ORM**: SQLite via Prisma (zero-config local file)
- **Timetable Solver**: Google OR-Tools CP-SAT (Python)
- **Authentication**: JWT
- **Testing**: Vitest (server), pytest (solver)
- **Export**: PDF, Excel, CSV
