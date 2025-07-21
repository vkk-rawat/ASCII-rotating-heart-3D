import numpy as np
import time
import os
import sys
import select

# ASCII characters from dark to bright
ascii_chars = " .,-~:;=!*#$@"

width = 80
height = 40
viewer_distance = 50

rotation_speed_x = 0.07
rotation_speed_y = 0.07

def heart_3d(u, v):
    x = 16 * (np.sin(u) ** 3)
    y = (13 * np.cos(u) - 5 * np.cos(2 * u) - 2 * np.cos(3 * u) - np.cos(4 * u))
    z = 5 * np.sin(v)
    return np.array([x, y, z])

def rotate_x(point, angle):
    c, s = np.cos(angle), np.sin(angle)
    y = point[1] * c - point[2] * s
    z = point[1] * s + point[2] * c
    return np.array([point[0], y, z])

def rotate_y(point, angle):
    c, s = np.cos(angle), np.sin(angle)
    x = point[0] * c + point[2] * s
    z = -point[0] * s + point[2] * c
    return np.array([x, point[1], z])

def project(point):
    factor = viewer_distance / (viewer_distance + point[2])
    x = int(width / 2 + factor * point[0])
    y = int(height / 2 - factor * point[1])
    return x, y

def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')

def main():
    global rotation_speed_x, rotation_speed_y
    angle_x, angle_y = 0, 0
    du, dv = 0.1, 0.1

    # Prepare terminal for non-blocking input
    import tty, termios
    original_settings = termios.tcgetattr(sys.stdin)
    tty.setcbreak(sys.stdin.fileno())

    print("Controls: a/d for X-speed, w/s for Y-speed (press Ctrl+C to exit)")
    time.sleep(2)

    try:
        while True:
            # Handle real-time keypresses (Unix terminals)
            if select.select([sys.stdin], [], [], 0.01)[0]:
                key = sys.stdin.read(1)
                if key == 'a':
                    rotation_speed_x -= 0.01
                elif key == 'd':
                    rotation_speed_x += 0.01
                elif key == 'w':
                    rotation_speed_y += 0.01
                elif key == 's':
                    rotation_speed_y -= 0.01

            screen = [[' ' for _ in range(width)] for _ in range(height)]
            brightness_buffer = [[-float('inf') for _ in range(width)] for _ in range(height)]

            u = 0
            while u < 2 * np.pi:
                v = -np.pi / 2
                while v < np.pi / 2:
                    point = heart_3d(u, v)
                    point = rotate_x(point, angle_x)
                    point = rotate_y(point, angle_y)
                    x2d, y2d = project(point)
                    brightness = point[2]
                    idx = int((brightness + 5) / 10 * (len(ascii_chars) - 1))
                    idx = max(0, min(len(ascii_chars) - 1, idx))
                    if 0 <= x2d < width and 0 <= y2d < height:
                        if brightness > brightness_buffer[y2d][x2d]:
                            brightness_buffer[y2d][x2d] = brightness
                            screen[y2d][x2d] = ascii_chars[idx]
                    v += dv
                u += du

            clear_screen()
            for row in screen:
                print(''.join(row))

            angle_x += rotation_speed_x
            angle_y += rotation_speed_y
            time.sleep(0.05)
    except KeyboardInterrupt:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, original_settings)

# Uncomment to run:
main()
