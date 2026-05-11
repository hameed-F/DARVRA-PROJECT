# 🎵 Ta-Dum: Augmented Reality Musical Instrument
**Authors:** Faisal Hameed & Rafay Tasneem

## 📝 Project Overview
Ta-Dum is an interactive Augmented Reality (AR) application that transforms a standard webcam feed into a multi-instrument musical interface(s). By leveraging Computer Vision and Real-time Gesture Tracking, users can play virtual drums, pianos, and other instruments without physical hardware.

## 🧠 How It Works (The Logic)
1. **Hand Tracking:** The system uses the **Mediapipe** library to detect 21 hand landmarks. We specifically track the coordinates of the **Index Finger Tip (ID 8)**.
2. **Collision Detection:** The app defines "Active Zones" on the screen where virtual buttons/instruments are located. When the finger coordinates overlap with these zones, a "hit" is registered.
3. **Audio Triggering:** Using the **Pygame Mixer**, the app triggers high-fidelity `.wav` or `.mp3` samples instantly upon detection to ensure low latency.
4. **UI Overlay:** **OpenCV** handles the real-time video processing, drawing the instrument graphics and selection menus directly onto the camera frames.

## 🎹 Key Features
- **Instrument Switching:** A top-bar menu allows users to toggle between **Drums, Piano, Organ, and Xylophone**.
- **Real-time Feedback:** Visual cues (like button color changes) occur when a note is struck.
- **Environment Compatible:** Optimized to run on standard hardware with a basic webcam.

## 🛠️ Technical Requirements
- **Python 3.11**
- **OpenCV:** For video processing and GUI.
- **Mediapipe:** For AI-based hand landmark detection.
- **Pygame:** For the audio engine.
- **NumPy (< 2.0):** For mathematical array handling of video frames.