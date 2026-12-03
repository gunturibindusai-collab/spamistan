# Spamistan 💬

## Overview

**Spamistan** is a simple web-based chat application built to demonstrate basic client–server communication.
The application allows users to exchange messages through a lightweight backend server and a browser-based interface.

The project is implemented using **HTML, CSS, JavaScript for the frontend** and **Python Flask for the backend**.
The application can be run locally using Python, and it is also **containerized using Docker** for easier deployment.

---

## Tech Stack

* **Frontend:** HTML, CSS, JavaScript
* **Backend:** Python (Flask)
* **Containerization:** Docker

---

## Project Structure

```
spamistan/
│
├── app.py
├── requirements.txt
├── index.html
├── login.html
├── login-styles.css
├── auth-script.js
├── chat.html
├── chat-styles.css
├── chat-script.js
├── Dockerfile
└── README.md
```

---

## Running the Project Locally

### 1. Clone the Repository

```bash
git clone https://github.com/gunturibindusai-collab/spamistan.git
cd spamistan
```

### 2. Create Virtual Environment (optional but recommended)

```bash
python -m venv venv
```

Activate it:

**Windows (PowerShell)**

```powershell
venv\Scripts\Activate.ps1
```

**Linux / macOS**

```bash
source venv/bin/activate
```

---

### 3. Install Dependencies

All required Python packages are listed in **requirements.txt**.

```bash
pip install -r requirements.txt
```

---

### 4. Run the Flask Server

```bash
python app.py
```

The application will start on:

```
http://localhost:5000
```

Open the URL in your browser to use the chat app.

---

## Running with Docker 🐳

Build and run the image from this fork's checkout.

```bash
docker build -t spamistan-local .
docker run --rm -p 127.0.0.1:5000:5000 spamistan-local
```

Open `http://localhost:5000`. To keep chat data across container runs, mount a volume at `/data` and start the server there.

```bash
docker run --rm -p 127.0.0.1:5000:5000 -v spamistan-data:/data -w /data spamistan-local python /app/app.py
```

The upstream project also publishes a prebuilt image.

### Pull the Image

```bash
docker pull iamashwink/spamistan:V2
```

### Run the Container

```bash
docker run -p 5000:5000 iamashwink/spamistan:V2
```

Now open:

```
http://localhost:5000
```

---

## Purpose of the Project

This project was built as a learning exercise to explore:

* Full-stack web development
* Backend APIs using Flask
* Client–server communication
* Containerizing applications using Docker

