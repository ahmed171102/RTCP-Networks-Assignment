"""
================================================================================
                    RTP/RTSP VIDEO STREAMING SERVER
================================================================================
FILE: Server.py
PURPOSE: Streams video to clients using RTP over UDP

YOUR ASSIGNMENT WORK:
---------------------
★ SERVER SIDE RTP (You implemented):
    - Grab video frame from file
    - Add RTP headers (sequence number, timestamp)
    - Create UDP segment
    - Send to UDP socket

PROVIDED FOR YOU:
-----------------
    - RTSP command handling (SETUP, PLAY, PAUSE, TEARDOWN)

HOW TO RUN:
-----------
    python Server.py [port] [video_file]
    python Server.py                      # Uses defaults: port 8554, movie.Mjpeg
    python Server.py 8554 movie.Mjpeg     # Explicit parameters

================================================================================
"""

import socket
import threading
import time
import os

# Import our helper classes
from RtpPacket import RtpPacket
from VideoStream import VideoStream, create_test_video


class RTSPServer:
    """
    RTSP/RTP Video Streaming Server.
    
    This server:
    1. Listens for RTSP commands on TCP (control channel)
    2. Streams video frames via RTP on UDP (data channel)
    
    States:
    -------
    INIT     -> Waiting for SETUP
    READY    -> Ready to play (after SETUP or PAUSE)
    PLAYING  -> Currently streaming video
    """
    
    # ==================== CONSTANTS ====================
    
    FRAME_PERIOD = 50   # Milliseconds between frames (50ms = 20 fps)
    MJPEG_TYPE = 26     # RTP payload type for MJPEG video
    
    
    # ==================== INITIALIZATION ====================
    
    def __init__(self, port, video_file="movie.Mjpeg"):
        """
        Initialize the server.
        
        Parameters:
        -----------
        port : int
            TCP port for RTSP commands
        video_file : str
            Path to MJPEG video file
        """
        self.port = port
        self.video_file = video_file
        
        # Client info (set when client connects)
        self.client_addr = None       # Client IP address
        self.client_rtp_port = None   # Client's UDP port for receiving video
        
        # Video streaming
        self.video_stream = None      # VideoStream object
        self.rtp_socket = None        # UDP socket for sending RTP
        
        # Session info
        self.session_id = "123456"    # Simple session ID
        self.seq_num = 0              # RTP sequence number (★ YOUR WORK)
        self.ssrc = 12345             # Sender identifier
        
        # State management
        self.is_playing = threading.Event()  # Flag: are we streaming?
        self.state = "INIT"
    
    
    # ==================== SERVER START ====================
    
    def start(self):
        """
        Start the RTSP server.
        
        This:
        1. Checks if video file exists (creates test video if not)
        2. Opens TCP socket for RTSP
        3. Waits for client connections
        """
        
        # Check for video file, create if needed
        if not os.path.exists(self.video_file):
            print(f"[!] Video file '{self.video_file}' not found.")
            print("[*] Creating test video...")
            if not create_test_video(self.video_file):
                print("[!] Failed to create video. Install Pillow: pip install Pillow")
                return
        
        # Create TCP socket for RTSP
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind(('', self.port))
        server_socket.listen(5)
        
        # Print startup banner
        print("=" * 60)
        print("         RTP/RTSP VIDEO STREAMING SERVER")
        print("=" * 60)
        print(f"  RTSP Port : {self.port}")
        print(f"  Video File: {self.video_file}")
        print("=" * 60)
        print("\n  Waiting for client connection...\n")
        
        # Main loop: accept clients
        while True:
            client_socket, client_addr = server_socket.accept()
            print(f"[+] Client connected: {client_addr}")
            self.client_addr = client_addr[0]
            
            # Reset for new client
            self.state = "INIT"
            self.seq_num = 0
            
            # Handle client in separate thread
            thread = threading.Thread(target=self.handle_client, args=(client_socket,))
            thread.daemon = True
            thread.start()
    
    
    # ==================== RTSP HANDLING (PROVIDED) ====================
    
    def handle_client(self, client_socket):
        """
        Handle RTSP requests from a client.
        
        This is the CONTROL channel (TCP).
        Receives: SETUP, PLAY, PAUSE, TEARDOWN commands
        """
        while True:
            try:
                request = client_socket.recv(1024).decode()
                if not request:
                    break
                
                print(f"\n{'='*50}")
                print(f">>> RTSP REQUEST:")
                print(f"{'='*50}")
                print(request)
                
                response = self.process_request(request)
                client_socket.send(response.encode())
                
                print(f"<<< RTSP RESPONSE:")
                print(response)
                
            except Exception as e:
                print(f"[!] Error: {e}")
                break
        
        print("[!] Client disconnected")
    
    def process_request(self, request):
        """
        Parse RTSP request and call appropriate handler.
        """
        lines = request.split('\r\n')
        request_line = lines[0].split(' ')
        request_type = request_line[0]
        video_file = request_line[1]
        
        # Extract CSeq (sequence number for RTSP)
        cseq = 1
        for line in lines:
            if line.lower().startswith('cseq:'):
                cseq = int(line.split(' ')[1])
                break
        
        # Route to appropriate handler
        if request_type == "SETUP":
            return self.handle_setup(video_file, cseq, lines)
        elif request_type == "PLAY":
            return self.handle_play(cseq)
        elif request_type == "PAUSE":
            return self.handle_pause(cseq)
        elif request_type == "TEARDOWN":
            return self.handle_teardown(cseq)
        else:
            return f"RTSP/1.0 400 Bad Request\r\nCSeq: {cseq}\r\n\r\n"
    
    def handle_setup(self, video_file, cseq, lines):
        """Handle SETUP - prepare for streaming."""
        if self.state != "INIT":
            return f"RTSP/1.0 455 Method Not Valid\r\nCSeq: {cseq}\r\n\r\n"
        
        try:
            # Extract client's RTP port from request
            for line in lines:
                if 'client_port=' in line.lower():
                    self.client_rtp_port = int(line.split('=')[1].strip())
                    break
            
            # Open video stream
            self.video_stream = VideoStream(video_file)
            
            # Create UDP socket for RTP
            self.rtp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            
            self.seq_num = 0
            self.state = "READY"
            
            print(f"[SETUP] Video: {video_file}")
            print(f"[SETUP] Client RTP Port: {self.client_rtp_port}")
            
            return f"RTSP/1.0 200 OK\r\nCSeq: {cseq}\r\nSession: {self.session_id}\r\n\r\n"
            
        except FileNotFoundError:
            return f"RTSP/1.0 404 Not Found\r\nCSeq: {cseq}\r\n\r\n"
        except Exception as e:
            print(f"[!] SETUP error: {e}")
            return f"RTSP/1.0 500 Internal Error\r\nCSeq: {cseq}\r\n\r\n"
    
    def handle_play(self, cseq):
        """Handle PLAY - start streaming."""
        if self.state != "READY":
            return f"RTSP/1.0 455 Method Not Valid\r\nCSeq: {cseq}\r\n\r\n"
        
        self.state = "PLAYING"
        self.is_playing.set()
        
        # Start streaming in separate thread
        thread = threading.Thread(target=self.stream_video)
        thread.daemon = True
        thread.start()
        
        print("[PLAY] Started streaming")
        
        return f"RTSP/1.0 200 OK\r\nCSeq: {cseq}\r\nSession: {self.session_id}\r\n\r\n"
    
    def handle_pause(self, cseq):
        """Handle PAUSE - stop streaming temporarily."""
        if self.state != "PLAYING":
            return f"RTSP/1.0 455 Method Not Valid\r\nCSeq: {cseq}\r\n\r\n"
        
        self.state = "READY"
        self.is_playing.clear()
        
        print("[PAUSE] Streaming paused")
        
        return f"RTSP/1.0 200 OK\r\nCSeq: {cseq}\r\nSession: {self.session_id}\r\n\r\n"
    
    def handle_teardown(self, cseq):
        """Handle TEARDOWN - end session."""
        self.is_playing.clear()
        
        if self.video_stream:
            self.video_stream.close()
            self.video_stream = None
        
        self.state = "INIT"
        
        print("[TEARDOWN] Session ended")
        
        return f"RTSP/1.0 200 OK\r\nCSeq: {cseq}\r\nSession: {self.session_id}\r\n\r\n"
    
    
    # ==================== RTP STREAMING (★ YOUR WORK) ====================
    
    def stream_video(self):
        """
        ★★★ THIS IS THE MAIN PART YOU IMPLEMENTED ★★★
        
        Main streaming loop - sends video frames via RTP/UDP.
        
        The 4 Steps:
        ------------
        1. GRAB VIDEO FRAME    - Read next frame from video file
        2. ADD RTP HEADERS     - Add sequence number and timestamp
        3. CREATE UDP SEGMENT  - Package as RTP packet
        4. SEND TO UDP SOCKET  - Send to client
        
        Why Sequence Numbers?
        ---------------------
        UDP doesn't guarantee delivery. If packets arrive out of order
        or some are lost, the client can detect this using sequence numbers.
        
        Why Timestamps?
        ---------------
        The client needs to know WHEN to display each frame.
        We use: timestamp = frame_number × FRAME_PERIOD (50ms)
        So frame 1 plays at 50ms, frame 2 at 100ms, etc.
        """
        
        print(f"\n[STREAMING] Sending to {self.client_addr}:{self.client_rtp_port}")
        print("-" * 50)
        
        while self.is_playing.is_set():
            
            # ========== STEP 1: GRAB VIDEO FRAME ==========
            # Read the next JPEG frame from the video file
            frame = self.video_stream.next_frame()
            
            if frame is None:
                print("\n[STREAMING] End of video reached")
                self.is_playing.clear()
                break
            
            # Get frame number for timestamp calculation
            frame_number = self.video_stream.get_frame_number()
            
            # Calculate timestamp: when this frame should be displayed
            # Frame 1 -> 50ms, Frame 2 -> 100ms, Frame 3 -> 150ms, ...
            timestamp = frame_number * self.FRAME_PERIOD
            
            
            # ========== STEP 2: ADD RTP HEADERS ==========
            # Create RTP packet with header fields
            rtp_packet = RtpPacket()
            rtp_packet.encode(
                version=2,              # RTP version (always 2)
                padding=0,              # No padding
                extension=0,            # No extension
                cc=0,                   # No CSRC
                marker=0,               # Not end of frame
                payload_type=self.MJPEG_TYPE,  # 26 = MJPEG
                seq_num=self.seq_num,   # ★ SEQUENCE NUMBER
                timestamp=timestamp,     # ★ TIMESTAMP
                ssrc=self.ssrc,         # Sender ID
                payload=frame           # The actual video frame
            )
            
            
            # ========== STEP 3: CREATE UDP SEGMENT ==========
            # Get the complete packet (header + payload)
            packet = rtp_packet.get_packet()
            
            
            # ========== STEP 4: SEND TO UDP SOCKET ==========
            try:
                self.rtp_socket.sendto(
                    packet,
                    (self.client_addr, self.client_rtp_port)
                )
                
                # Log what we sent
                print(f"  Sent: Seq={self.seq_num:04d}, "
                      f"Time={timestamp:06d}ms, "
                      f"Size={len(packet)} bytes")
                
            except Exception as e:
                print(f"[!] Send error: {e}")
                break
            
            # Increment sequence number for next packet
            self.seq_num += 1
            
            # Wait before sending next frame (controls frame rate)
            # 50ms = 20 frames per second
            time.sleep(self.FRAME_PERIOD / 1000.0)


# ==================== MAIN ====================

if __name__ == "__main__":
    import sys
    
    # Default values
    port = 8554
    video_file = "movie.Mjpeg"
    
    # Parse command line arguments
    if len(sys.argv) > 1:
        port = int(sys.argv[1])
    if len(sys.argv) > 2:
        video_file = sys.argv[2]
    
    # Create and start server
    server = RTSPServer(port, video_file)
    
    try:
        server.start()
    except KeyboardInterrupt:
        print("\n[!] Server stopped by user")
