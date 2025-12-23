================================================================================
              RTP/RTSP VIDEO STREAMING PROJECT
================================================================================

WHAT IS THIS PROJECT?
---------------------
This project demonstrates how video streaming works over the internet,
similar to how YouTube or Netflix delivers video to your device.

It uses two protocols:
1. RTSP (Real Time Streaming Protocol) - For CONTROL (play, pause, stop)
2. RTP (Real-time Transport Protocol)  - For DATA (video frames)


FILES IN THIS PROJECT:
----------------------

+------------------+----------------------------------------------------------+
| FILE             | PURPOSE                                                  |
+------------------+----------------------------------------------------------+
| Server.py        | The VIDEO SERVER - streams video to clients              |
| Client.py        | The VIDEO CLIENT - receives and displays video           |
| RtpPacket.py     | Helper class for creating/reading RTP packets            |
| VideoStream.py   | Helper class for reading video frames from file          |
| movie.Mjpeg      | Sample video file (auto-generated if missing)            |
| README.txt       | This file - project documentation                        |
+------------------+----------------------------------------------------------+


HOW TO RUN:
-----------

Step 1: Open a terminal and start the server:
    python Server.py

Step 2: Open ANOTHER terminal and start the client:
    python Client.py 127.0.0.1 8554 25000 movie.Mjpeg

Step 3: In the client GUI:
    - Click "Setup" to initialize
    - Click "Play" to start video
    - Click "Pause" to pause
    - Click "Teardown" to stop


WHAT EACH BUTTON DOES:
----------------------

SETUP    -> Tells server: "I want to watch this video, here's my port number"
PLAY     -> Tells server: "Start sending me video frames"
PAUSE    -> Tells server: "Stop sending, but keep my session open"
TEARDOWN -> Tells server: "I'm done, close everything"


NETWORK FLOW:
-------------

    CLIENT                                    SERVER
    ------                                    ------
       |                                         |
       |  -------- SETUP (TCP) --------->       |  Client asks to watch video
       |  <------- 200 OK (TCP) ---------       |  Server says OK
       |                                         |
       |  -------- PLAY (TCP) ---------->       |  Client says "start video"
       |  <------- 200 OK (TCP) ---------       |  Server says OK
       |                                         |
       |  <======= RTP Frame 1 (UDP) ====       |  \
       |  <======= RTP Frame 2 (UDP) ====       |   } Video frames arrive
       |  <======= RTP Frame 3 (UDP) ====       |  /
       |           ...                          |
       |                                         |
       |  -------- PAUSE (TCP) --------->       |  Client says "pause"
       |  <------- 200 OK (TCP) ---------       |  Server stops sending
       |                                         |
       |  -------- TEARDOWN (TCP) ------>       |  Client says "goodbye"
       |  <------- 200 OK (TCP) ---------       |  Server closes session


REQUIREMENTS:
-------------
- Python 3.x
- Pillow library (pip install Pillow)


PROJECT STRUCTURE FOR YOUR ASSIGNMENT:
--------------------------------------

YOUR JOB (What you implemented):
    - Server side: RTP packet creation and UDP streaming
    - Client side: RTSP commands (SETUP, PLAY, PAUSE, TEARDOWN)

PROVIDED FOR YOU:
    - Server side: RTSP command handling
    - Client side: RTP packet receiving and display


================================================================================
