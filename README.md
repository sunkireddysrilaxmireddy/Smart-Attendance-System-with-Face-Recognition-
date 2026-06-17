# Smart Attendance System with Face Recognition & AI

A premium, web-based intelligent attendance tracking platform. Built with Python Flask, OpenCV, Dlib Face Recognition, and MySQL. It features role-based access, interactive statistics dashboard with Chart.js, real-time client-side face recognition, and data auditing logs with PDF and Excel exporting.

---

## 🛠️ Key Architectural Highlights
*   **True Hybrid Detection**: Features standard `dlib` face embedding analysis, with an **automatic fallback to Haar Cascade simulation mode** if compiler packages are missing on the target host. This allows instantaneous testing without setting up complex Visual Studio C++ compiling environments first.
*   **Role-Based Security Gates**: Custom decorators protect routes based on role sessions (`Admin` vs `Faculty`).
*   **Client-Side Capturing Loop**: Captures base64 frames directly from browser media channels and processes them asynchronously over POST APIs.
*   **Dynamic Data Visuals**: Renders status distributions and attendance indexes using Chart.js.
*   **Advanced Exports**: Custom Excel spreadsheets compiled using Pandas/OpenPyXL and layout-optimized PDF generation built with FPDF2.

---

## 📁 Workspace Directory Structure

```
smart-attendance-system/
│   app.py                  # Core Flask Application Server & API endpoints
│   config.py               # Environmental & Variable configurations
│   db_helper.py            # Database pooling, query runners, schema creators
│   face_helper.py          # Frame decoding, face mapping, and Euclidean matching
│   requirements.txt        # Python package dependencies mapping
│   schema.sql              # MySQL database layout schema
│   README.md               # Setup, compile, and running guide
│
├───static/
│   ├───css/
│   │       style.css       # Premium Dark-Mode styling sheet
│   ├───js/
│   │       main.js         # Webcam, overlays, beep chime, and API request scripts
│   └───uploads/
│       └───faces/          # Storage folder for enrolled profile photos
│
└───templates/
        base.html           # Main master layout (sidebar, navbar, role badges)
        login.html          # Authentication login card
        dashboard.html      # Stats, charts widgets, recent audit trail
        register.html       # Student metadata entry and webcam enrollment camera
        students.html       # Registered students listing, filters, deletion trigger
        attendance.html     # Attendance camera scanning chamber & manual override
        reports.html        # Comprehensive filter panel, audit table, PDF/Excel buttons
```

---

## 📋 Pre-requisites & Local Environment Setup

Ensure you have the following installed on your machine:
*   [Python 3.8 - 3.11](https://www.python.org/downloads/) (Dlib compatibility is best on Python <= 3.11)
*   [MySQL Server](https://dev.mysql.com/downloads/installer/) (e.g., MySQL Community Server or via XAMPP)

---

## ⚙️ Quick Start Installation Guide

### Step 1: Create a Python Virtual Environment
Open terminal/cmd in the project root directory and run:
```bash
# Create virtual environment
python -m venv venv

# Activate on Windows (cmd)
venv\Scripts\activate
# OR on PowerShell
.\venv\Scripts\Activate.ps1
```

### Step 2: Install Libraries
To run the system in **Simulation Mode** (which does not require compiler setups):
1.  Open [requirements.txt](file:///c:/Users/S%20Srilakshmi/OneDrive/Desktop/pro/requirements.txt) and delete or comment out the `face-recognition==1.3.0` line.
2.  Run:
    ```bash
    pip install -r requirements.txt
    ```
    *(The system will run, open your camera, detect face bounding boxes, and log attendance correctly via simulation fallback).*

---

### 🧠 Compiling standard `face_recognition` (Full AI Mode)
To compile the high-accuracy `face_recognition` / `dlib` library on Windows, follow these compilation steps:

1.  **Install Visual Studio Build Tools**:
    *   Download [Visual Studio Installer](https://visualstudio.microsoft.com/downloads/).
    *   During installation, select **Desktop development with C++** workload.
    *   Ensure **MSVC v143 - VS 2022 C++ x64/x86 build tools** and **Windows 11 SDK** (or Windows 10 SDK) are checked.
2.  **Install CMake**:
    ```bash
    pip install cmake
    ```
3.  **Install Dlib**:
    ```bash
    pip install dlib
    ```
4.  **Install Face Recognition**:
    ```bash
    pip install face-recognition
    ```
5.  Restore the original `requirements.txt` state and install the rest:
    ```bash
    pip install -r requirements.txt
    ```

---

### Step 3: Database Setup
1.  Open your MySQL command-line client or phpMyAdmin.
2.  Import the schema:
    ```sql
    SOURCE c:/Users/S Srilakshmi/OneDrive/Desktop/pro/schema.sql;
    ```
    *(Alternatively, the application helper `db_helper.py` will try to automatically execute `schema.sql` on first run if it can successfully connect to the MySQL database server at the port specified in your configurations).*
3.  **(Optional)** If you have a custom username or password for MySQL, modify the credentials inside [config.py](file:///c:/Users/S%20Srilakshmi/OneDrive/Desktop/pro/config.py):
    ```python
    DB_HOST = 'localhost'
    DB_USER = 'root'
    DB_PASSWORD = 'your_mysql_password_here'
    DB_PORT = 3306
    ```

---

## 🚀 Running the Application

Once your virtual environment is active and database is configured, start the web server:
```bash
python app.py
```

Open your web browser and navigate to:
👉 **`http://localhost:5000`**

### Default Authentications:
| Account Role | Username | Password | Purpose |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin` | `admin123` | Can enroll students, view lists, delete records, query reports |
| **Faculty In-charge** | `faculty` | `faculty123` | Can start scanning sessions, mark manual inputs, query reports |

---

## 📈 System Workflow & Operations

1.  **Face Enrollment**:
    *   Log in as `admin`.
    *   Go to **Register Student**. Fill in details (Student ID, Name, Department, Semester).
    *   Click **Start Camera**, align the student's face, click **Capture Snapshot**, and then click **Register & Enroll Face**.
    *   The student's face 128-float mapping array is now registered in the database, and their thumbnail saved on disk.
2.  **Face Scanning**:
    *   Log in as `faculty` (or `admin`).
    *   Go to **Scanner Session**. Select the target class/subject from the dropdown.
    *   Click **Start Scanner**.
    *   The camera feed activates. When an enrolled student looks at the camera, a green bounding box with their name and matching confidence is rendered, and an audible beep chimes.
    *   Their attendance is instantly registered as `Present` in the database logs for the current subject today.
3.  **Audits & Reports**:
    *   Navigate to **Reports & Logs**.
    *   Use date range pickers, roll numbers, or statuses to filter logs.
    *   Click **Export to Excel** or **Export to PDF** to download high-fidelity reports instantly.
