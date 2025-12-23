"""
================================================================================
                    RTP/RTSP VIDEO STREAMING CLIENT
================================================================================
FILE: Client.py
PURPOSE: Receives and displays video from server

YOUR ASSIGNMENT WORK:
---------------------
★ CLIENT SIDE RTSP (You implemented):
    - Send SETUP command
    - Send PLAY command  
    - Send PAUSE command
    - Send TEARDOWN command

PROVIDED FOR YOU:
-----------------
    - RTP packet receiving
    - Video display (GUI)

HOW TO RUN:
-----------
    python Client.py <server_ip> <server_port> <rtp_port> <video_file>
    
    Example:
    python Client.py 127.0.0.1 8554 25000 movie.Mjpeg

================================================================================
"""

import socket
import threading
import tkinter as tk
from tkinter import messagebox
import io

# Import our RTP packet class
from RtpPacket import RtpPacket


class RTSPClient:
    """
    RTSP/RTP Video Streaming Client with GUI.
    
    This client:
    1. Sends RTSP commands on TCP (control channel)  - ★ YOUR WORK
    2. Receives video frames via RTP on UDP (data channel)
    
    States:
    -------
    INIT     -> Not connected
    READY    -> Connected, waiting to play
    PLAYING  -> Receiving video
    """
    
    # State constants
    INIT = 0
    READY = 1
    PLAYING = 2
    
    
    # ==================== INITIALIZATION ====================
    
    def __init__(self, master, server_addr, server_port, rtp_port, video_file):
        """
        Initialize the client.
        
        Parameters:
        -----------
        master : tk.Tk
            Tkinter root window
        server_addr : str
            Server IP address
        server_port : int
            Server RTSP port
        rtp_port : int
            Local port to receive RTP packets
        video_file : str
            Name of video file to request
        """
        self.master = master
        self.server_addr = server_addr
        self.server_port = int(server_port)
        self.rtp_port = int(rtp_port)
        self.video_file = video_file
        
        # State
        self.state = self.INIT
        self.rtsp_seq = 0         # RTSP request sequence number
        self.session_id = None    # Session ID from server
        
        # Sockets
        self.rtsp_socket = None   # TCP socket for RTSP
        self.rtp_socket = None    # UDP socket for RTP
        
        # Threading
        self.play_event = threading.Event()
        self.teardown_ack = False
        
        # Statistics
        self.frame_count = 0
        self.packets_lost = 0
        self.last_seq = -1
        
        # Check for Pillow (needed for displaying images)
        try:
            from PIL import Image, ImageTk
            self.has_pillow = True
        except ImportError:
            self.has_pillow = False
            print("[!] Pillow not installed. Video display disabled.")
            print("    Run: pip install Pillow")
        
        # Create GUI and connect
        self.setup_gui()
        self.connect_to_server()
    
    
    # ==================== GUI SETUP ====================
    
    def setup_gui(self):
        """Create the GUI with video display and control buttons."""
        
        self.master.title("RTP/RTSP Video Client")
        self.master.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.master.configure(bg='#2b2b2b')
        
        # Set window size (width x height)
        self.master.geometry("700x520")
        self.master.resizable(True, True)  # Allow resizing
        
        # Main frame
        main_frame = tk.Frame(self.master, bg='#2b2b2b')
        main_frame.pack(padx=15, pady=15, fill=tk.BOTH, expand=True)
        
        # Video display area (sized for 640x360 video)
        self.video_label = tk.Label(
            main_frame,
            text="Click 'Setup' then 'Play'",
            bg="black",
            fg="white",
            font=('Arial', 14)
        )
        self.video_label.pack(pady=10)
        
        # Set fixed pixel size for video display using a frame
        self.video_label.configure(width=80, height=22)  # Character-based size
        
        # Button frame
        btn_frame = tk.Frame(main_frame, bg='#2b2b2b')
        btn_frame.pack(pady=10)
        
        btn_config = {'width': 10, 'font': ('Arial', 10), 'pady': 5}
        
        # SETUP button
        tk.Button(
            btn_frame, text="Setup",
            command=self.setup_movie,
            bg='#4CAF50', fg='white', **btn_config
        ).grid(row=0, column=0, padx=5)
        
        # PLAY button
        tk.Button(
            btn_frame, text="Play",
            command=self.play_movie,
            bg='#2196F3', fg='white', **btn_config
        ).grid(row=0, column=1, padx=5)
        
        # PAUSE button
        tk.Button(
            btn_frame, text="Pause",
            command=self.pause_movie,
            bg='#FF9800', fg='white', **btn_config
        ).grid(row=0, column=2, padx=5)
        
        # TEARDOWN button
        tk.Button(
            btn_frame, text="Teardown",
            command=self.teardown_movie,
            bg='#f44336', fg='white', **btn_config
        ).grid(row=0, column=3, padx=5)
        
        # Status label
        self.status_label = tk.Label(
            main_frame, text="State: INIT",
            bg='#2b2b2b', fg='white', font=('Arial', 10)
        )
        self.status_label.pack(pady=5)
        
        # Statistics label
        self.stats_label = tk.Label(
            main_frame, text="Frames: 0 | Lost: 0",
            bg='#2b2b2b', fg='#888', font=('Arial', 9)
        )
        self.stats_label.pack()
    
    
    # ==================== CONNECTION ====================
    
    def connect_to_server(self):
        """
        Connect to RTSP server via TCP.
        
        TCP is used for the CONTROL channel (RTSP commands).
        """
        try:
            self.rtsp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.rtsp_socket.connect((self.server_addr, self.server_port))
            print(f"[+] Connected to server {self.server_addr}:{self.server_port}")
        except Exception as e:
            messagebox.showerror("Connection Error", f"Cannot connect to server:\n{e}")
            self.master.destroy()
    
    
    # ==================== RTSP COMMANDS (★ YOUR WORK) ====================
    
    def setup_movie(self):
        """
        ★ SETUP COMMAND ★
        
        Send SETUP request to initialize the stream.
        
        What this does:
        1. Tells server which video we want
        2. Tells server our RTP port (where to send video)
        3. Server responds with session ID
        
        RTSP Request Format:
        --------------------
        SETUP movie.Mjpeg RTSP/1.0
        CSeq: 1
        Transport: RTP/UDP; client_port=25000
        
        """
        if self.state != self.INIT:
            messagebox.showwarning("Warning", "Already set up!")
            return
        
        # Increment sequence number
        self.rtsp_seq += 1
        
        # Build RTSP SETUP request
        request = (
            f"SETUP {self.video_file} RTSP/1.0\r\n"
            f"CSeq: {self.rtsp_seq}\r\n"
            f"Transport: RTP/UDP; client_port={self.rtp_port}\r\n"
            f"\r\n"
        )
        
        # Send request
        self.rtsp_socket.send(request.encode())
        print(f"\n>>> SETUP Request:\n{request}")
        
        # Parse response
        if self.parse_response() == 200:
            self.state = self.READY
            self.status_label.config(text="State: READY")
            
            # Open UDP socket for receiving RTP packets
            self.rtp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.rtp_socket.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 262144)  # 256KB buffer
            self.rtp_socket.settimeout(0.5)
            self.rtp_socket.bind(('', self.rtp_port))
            print(f"[+] RTP socket listening on port {self.rtp_port}")
    
    def play_movie(self):
        """
        ★ PLAY COMMAND ★
        
        Send PLAY request to start receiving video.
        
        What this does:
        1. Tells server to start sending video frames
        2. Server begins RTP streaming
        
        RTSP Request Format:
        --------------------
        PLAY movie.Mjpeg RTSP/1.0
        CSeq: 2
        Session: 123456
        
        """
        if self.state != self.READY:
            messagebox.showwarning("Warning", "Click Setup first!")
            return
        
        # Increment sequence number
        self.rtsp_seq += 1
        
        # Build RTSP PLAY request
        request = (
            f"PLAY {self.video_file} RTSP/1.0\r\n"
            f"CSeq: {self.rtsp_seq}\r\n"
            f"Session: {self.session_id}\r\n"
            f"\r\n"
        )
        
        # Send request
        self.rtsp_socket.send(request.encode())
        print(f"\n>>> PLAY Request:\n{request}")
        
        # Parse response
        if self.parse_response() == 200:
            self.state = self.PLAYING
            self.status_label.config(text="State: PLAYING")
            
            # Start receiving RTP packets in separate thread
            self.play_event.set()
            thread = threading.Thread(target=self.receive_rtp)
            thread.daemon = True
            thread.start()
    
    def pause_movie(self):
        """
        ★ PAUSE COMMAND ★
        
        Send PAUSE request to temporarily stop video.
        
        What this does:
        1. Tells server to stop sending frames
        2. Session stays open (can resume with PLAY)
        
        RTSP Request Format:
        --------------------
        PAUSE movie.Mjpeg RTSP/1.0
        CSeq: 3
        Session: 123456
        
        """
        if self.state != self.PLAYING:
            messagebox.showwarning("Warning", "Not playing!")
            return
        
        # Increment sequence number
        self.rtsp_seq += 1
        
        # Build RTSP PAUSE request
        request = (
            f"PAUSE {self.video_file} RTSP/1.0\r\n"
            f"CSeq: {self.rtsp_seq}\r\n"
            f"Session: {self.session_id}\r\n"
            f"\r\n"
        )
        
        # Send request
        self.rtsp_socket.send(request.encode())
        print(f"\n>>> PAUSE Request:\n{request}")
        
        # Parse response
        if self.parse_response() == 200:
            self.state = self.READY
            self.status_label.config(text="State: PAUSED")
            self.play_event.clear()
    
    def teardown_movie(self):
        """
        ★ TEARDOWN COMMAND ★
        
        Send TEARDOWN request to end the session.
        
        What this does:
        1. Tells server to close the session
        2. All resources are released
        
        RTSP Request Format:
        --------------------
        TEARDOWN movie.Mjpeg RTSP/1.0
        CSeq: 4
        Session: 123456
        
        """
        if self.state == self.INIT:
            messagebox.showwarning("Warning", "Not set up!")
            return
        
        # Increment sequence number
        self.rtsp_seq += 1
        
        # Build RTSP TEARDOWN request
        request = (
            f"TEARDOWN {self.video_file} RTSP/1.0\r\n"
            f"CSeq: {self.rtsp_seq}\r\n"
            f"Session: {self.session_id}\r\n"
            f"\r\n"
        )
        
        # Send request
        self.rtsp_socket.send(request.encode())
        print(f"\n>>> TEARDOWN Request:\n{request}")
        
        # Parse response
        if self.parse_response() == 200:
            self.state = self.INIT
            self.status_label.config(text="State: INIT")
            self.teardown_ack = True
            self.play_event.clear()
            
            if self.rtp_socket:
                self.rtp_socket.close()
    
    
    # ==================== RESPONSE PARSING ====================
    
    def parse_response(self):
        """
        Parse RTSP response from server.
        
        Response Format:
        ----------------
        RTSP/1.0 200 OK
        CSeq: 1
        Session: 123456
        
        Returns:
        --------
        int : Status code (200 = OK, -1 = error)
        """
        try:
            response = self.rtsp_socket.recv(1024).decode()
            print(f"<<< Response:\n{response}")
            
            lines = response.split('\r\n')
            
            # Extract status code (e.g., "RTSP/1.0 200 OK" -> 200)
            status = int(lines[0].split(' ')[1])
            
            # Extract session ID if present
            for line in lines:
                if line.lower().startswith('session:'):
                    self.session_id = line.split(' ')[1].split(';')[0]
            
            return status
            
        except Exception as e:
            print(f"[!] Parse error: {e}")
            return -1
    
    
    # ==================== RTP RECEIVING (PROVIDED) ====================
    
    def receive_rtp(self):
        """
        Receive RTP packets and display video frames.
        
        This runs in a separate thread while playing.
        """
        print("\n[RTP] Starting to receive packets...")
        
        while self.play_event.is_set() and not self.teardown_ack:
            try:
                # Receive UDP packet (65535 = max UDP packet size)
                data, _ = self.rtp_socket.recvfrom(65535)
                
                if data:
                    # Decode RTP packet
                    rtp = RtpPacket()
                    rtp.decode(data)
                    
                    # Get sequence number
                    seq = rtp.get_sequence_number()
                    
                    # Check for packet loss
                    if self.last_seq != -1 and seq > self.last_seq + 1:
                        lost = seq - self.last_seq - 1
                        self.packets_lost += lost
                        print(f"[!] Lost {lost} packet(s)")
                    
                    self.last_seq = seq
                    
                    # Display the frame
                    self.display_frame(rtp.get_payload())
                    
                    # Update statistics
                    self.frame_count += 1
                    self.update_stats()
                    
            except socket.timeout:
                continue
            except Exception as e:
                if self.play_event.is_set():
                    print(f"[!] RTP error: {e}")
                break
    
    def display_frame(self, frame_data):
        """Display a video frame in the GUI."""
        if not self.has_pillow:
            return
        
        try:
            from PIL import Image, ImageTk
            
            # Convert JPEG bytes to image
            image = Image.open(io.BytesIO(frame_data))
            
            # Resize image to fit display area (640x360)
            # You can change these values to resize the video
            display_width = 640
            display_height = 360
            image = image.resize((display_width, display_height), Image.Resampling.LANCZOS)
            
            photo = ImageTk.PhotoImage(image)
            
            # Update display
            self.video_label.configure(image=photo, width=display_width, height=display_height)
            self.video_label.image = photo  # Keep reference
            
        except Exception as e:
            print(f"[!] Display error: {e}")
    
    def update_stats(self):
        """Update statistics display."""
        self.stats_label.config(
            text=f"Frames: {self.frame_count} | Lost: {self.packets_lost}"
        )
    
    def on_closing(self):
        """Handle window close button."""
        if self.state != self.INIT:
            self.teardown_movie()
        if self.rtsp_socket:
            self.rtsp_socket.close()
        self.master.destroy()


# ==================== MAIN ====================

if __name__ == "__main__":
    import sys
    
    # Check command line arguments
    if len(sys.argv) != 5:
        print("\n" + "=" * 60)
        print("         RTP/RTSP VIDEO STREAMING CLIENT")
        print("=" * 60)
        print("\nUsage:")
        print("  python Client.py <Server_IP> <Server_Port> <RTP_Port> <Video>")
        print("\nExample:")
        print("  python Client.py 127.0.0.1 8554 25000 movie.Mjpeg")
        print("\nParameters:")
        print("  Server_IP   - IP address of the streaming server")
        print("  Server_Port - RTSP port on server (usually 8554)")
        print("  RTP_Port    - Local port to receive video (e.g., 25000)")
        print("  Video       - Name of video file on server")
        print("=" * 60 + "\n")
        sys.exit(1)
    
    # Parse arguments
    server_addr = sys.argv[1]
    server_port = sys.argv[2]
    rtp_port = sys.argv[3]
    video_file = sys.argv[4]
    
    # Print startup info
    print("\n" + "=" * 60)
    print("         RTP/RTSP VIDEO STREAMING CLIENT")
    print("=" * 60)
    print(f"  Server     : {server_addr}:{server_port}")
    print(f"  RTP Port   : {rtp_port}")
    print(f"  Video File : {video_file}")
    print("=" * 60 + "\n")
    
    # Create and run GUI
    root = tk.Tk()
    client = RTSPClient(root, server_addr, server_port, rtp_port, video_file)
    root.mainloop()
