#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windowsx.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

#pragma comment(lib, "Ws2_32.lib")

#define PORT 47831
#define ANIM_TIMER 1
#define POLL_TIMER 2
#define ANIM_MS 16
#define POLL_MS 500
#define BOOT_STEP_MS 480
#define BOOT_DURATION_MS 3900
#define SCALE 3
#define ORB_SIZE 144

static HWND g_hwnd;
static SOCKET g_socket = INVALID_SOCKET;
static BOOL g_boot = TRUE, g_drag = FALSE, g_drag_moved = FALSE;
static BOOL g_mic_enabled = TRUE;
static POINT g_drag_offset = {0,0}, g_drag_start = {0,0};
static int g_boot_lines = 0;
static COLORREF g_state_color = RGB(65,190,225);
static DWORD g_started;

static BOOL ConnectBackend(void) {
    if (g_socket != INVALID_SOCKET) return TRUE;
    SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s == INVALID_SOCKET) return FALSE;

    struct sockaddr_in a;
    ZeroMemory(&a, sizeof(a));
    a.sin_family = AF_INET;
    a.sin_port = htons(PORT);
    inet_pton(AF_INET, "127.0.0.1", &a.sin_addr);

    u_long nb = 1;
    ioctlsocket(s, FIONBIO, &nb);
    connect(s, (struct sockaddr*)&a, sizeof(a));

    fd_set wf;
    FD_ZERO(&wf);
    FD_SET(s, &wf);
    struct timeval tv = {0, 100000};
    int ready = select(0, NULL, &wf, NULL, &tv);
    int err = 1, len = sizeof(err);
    if (ready <= 0 || getsockopt(s, SOL_SOCKET, SO_ERROR, (char*)&err, &len) != 0 || err != 0) {
        closesocket(s);
        return FALSE;
    }

    nb = 0;
    ioctlsocket(s, FIONBIO, &nb);
    DWORD timeout = 120;
    setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, (const char*)&timeout, sizeof(timeout));
    setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, (const char*)&timeout, sizeof(timeout));
    g_socket = s;
    return TRUE;
}

static void PollBackend(void) {
    if (!ConnectBackend()) return;
    if (send(g_socket, "GET\n", 4, 0) <= 0) {
        closesocket(g_socket);
        g_socket = INVALID_SOCKET;
        return;
    }

    char b[128] = {0};
    int n = recv(g_socket, b, 127, 0);
    if (n <= 0) {
        closesocket(g_socket);
        g_socket = INVALID_SOCKET;
        return;
    }
    b[n] = 0;

    if (!strncmp(b, "listening", 9)) g_state_color = RGB(72,220,245);
    else if (!strncmp(b, "processing", 10) || !strncmp(b, "thinking", 8)) g_state_color = RGB(255,190,105);
    else if (!strncmp(b, "speaking", 8)) g_state_color = RGB(105,235,165);
    else if (!strncmp(b, "error", 5)) g_state_color = RGB(255,100,115);
    else g_state_color = g_mic_enabled ? RGB(65,190,225) : RGB(115,130,145);

    char *m = strchr(b, '|');
    if (m) g_mic_enabled = (m[1] == '1');
}

static void SendToggle(void) {
    if (!ConnectBackend()) return;
    if (send(g_socket, "TOGGLE\n", 7, 0) <= 0) {
        closesocket(g_socket);
        g_socket = INVALID_SOCKET;
    }
}

/* Very short system-generated tones; kept off the UI thread. */
static DWORD WINAPI ToneThread(LPVOID arg) {
    DWORD frequency = (DWORD)(ULONG_PTR)arg;
    Beep(frequency, 38);
    return 0;
}

static void PlaySoftTone(BOOL ready) {
    HANDLE thread = CreateThread(NULL, 0, ToneThread,
        (LPVOID)(ULONG_PTR)(ready ? 1040 : 720), 0, NULL);
    if (thread) CloseHandle(thread);
}

static COLORREF ScaleColor(COLORREF c, float k) {
    int r = (int)(GetRValue(c) * k);
    int g = (int)(GetGValue(c) * k);
    int b = (int)(GetBValue(c) * k);
    if (r > 255) r = 255; if (g > 255) g = 255; if (b > 255) b = 255;
    return RGB(r, g, b);
}

static void DrawArc(HDC dc, int cx, int cy, int radius, float start, float sweep,
                    COLORREF color, int thickness) {
    POINT pts[72];
    int count = 56;
    for (int i = 0; i <= count; ++i) {
        float a = (start + sweep * ((float)i / (float)count)) * 0.01745329252f;
        pts[i].x = cx + (int)(cosf(a) * radius);
        pts[i].y = cy + (int)(sinf(a) * radius);
    }
    HPEN pen = CreatePen(PS_SOLID, thickness, color);
    HGDIOBJ old = SelectObject(dc, pen);
    Polyline(dc, pts, count + 1);
    SelectObject(dc, old);
    DeleteObject(pen);
}

static void DrawOrb(HDC dc, int w, int h) {
    const int u = SCALE;
    const int cx = w / 2, cy = h / 2;
    float t = (float)GetTickCount() * 0.001f;
    float breathe = 0.5f + 0.5f * sinf(t * 1.65f);
    float pulse = 0.92f + 0.08f * breathe;
    COLORREF glow = g_state_color;

    /* Fine circular outlines, with rotating open arcs rather than square UI blocks. */
    HPEN ring = CreatePen(PS_SOLID, 1, ScaleColor(glow, 0.32f + 0.12f * breathe));
    HGDIOBJ oldPen = SelectObject(dc, ring);
    HGDIOBJ oldBrush = SelectObject(dc, GetStockObject(HOLLOW_BRUSH));
    Ellipse(dc, cx - 48*u, cy - 48*u, cx + 48*u, cy + 48*u);
    Ellipse(dc, cx - 34*u, cy - 34*u, cx + 34*u, cy + 34*u);
    SelectObject(dc, oldPen);
    SelectObject(dc, oldBrush);
    DeleteObject(ring);

    DrawArc(dc, cx, cy, 55*u, t * 38.0f, 104.0f, ScaleColor(glow, 0.95f), 2*u);
    DrawArc(dc, cx, cy, 55*u, -t * 27.0f + 155.0f, 62.0f, ScaleColor(glow, 0.65f), 2*u);
    DrawArc(dc, cx, cy, 42*u, t * 52.0f + 35.0f, 78.0f, ScaleColor(glow, 0.82f), 2*u);

    int core = (int)(10.0f * pulse * u);
    HBRUSH coreBrush = CreateSolidBrush(ScaleColor(glow, 0.18f + 0.12f * breathe));
    HPEN corePen = CreatePen(PS_SOLID, 1, ScaleColor(glow, 0.85f));
    HGDIOBJ op = SelectObject(dc, corePen);
    HGDIOBJ ob = SelectObject(dc, coreBrush);
    Ellipse(dc, cx - core, cy - core, cx + core, cy + core);
    SelectObject(dc, op);
    SelectObject(dc, ob);
    DeleteObject(corePen);
    DeleteObject(coreBrush);

    /* Small circular satellites; no square particles. */
    for (int i = 0; i < 3; ++i) {
        float a = t * (i == 1 ? -0.42f : 0.31f) + i * 2.0943951f;
        int x = cx + (int)(cosf(a) * 55.0f * u);
        int y = cy + (int)(sinf(a) * 55.0f * u);
        int r = (i == 0) ? 2*u : 1*u;
        HBRUSH dot = CreateSolidBrush(ScaleColor(glow, 0.8f));
        HGDIOBJ od = SelectObject(dc, dot);
        Ellipse(dc, x-r, y-r, x+r+1, y+r+1);
        SelectObject(dc, od);
        DeleteObject(dot);
    }
}

static void DrawBoot(HDC dc, int w, int h) {
    static const wchar_t *lines[] = {
        L"Initialisation du noyau",
        L"Chargement des modules vocaux",
        L"Detection du mot de reveil",
        L"Connexion aux services IA",
        L"Preparation de la synthese vocale",
        L"Initialisation du microphone",
        L"J.A.R.V.I.S. est pret"
    };

    HFONT title = CreateFontW(-22 * SCALE, 0, 0, 0, FW_LIGHT, FALSE, FALSE, FALSE,
        DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY,
        DEFAULT_PITCH | FF_DONTCARE, L"Segoe UI Light");
    HFONT body = CreateFontW(-13 * SCALE, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE,
        DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY,
        DEFAULT_PITCH | FF_DONTCARE, L"Segoe UI");

    SetBkMode(dc, TRANSPARENT);
    HGDIOBJ old = SelectObject(dc, title);
    SetTextColor(dc, RGB(110,225,245));
    TextOutW(dc, 28*SCALE, 22*SCALE, L"J.A.R.V.I.S.", 12);
    SelectObject(dc, body);
    SetTextColor(dc, RGB(105,145,160));
    TextOutW(dc, 30*SCALE, 54*SCALE, L"PERSONAL ASSISTANT  /  STARTUP", 31);

    for (int i = 0; i < g_boot_lines && i < 7; ++i) {
        int y = (91 + i * 21) * SCALE;
        float k = (i == g_boot_lines - 1) ? 1.0f : 0.78f;
        COLORREF c = (i == 6) ? RGB(125,240,180) : ScaleColor(RGB(145,195,210), k);
        HBRUSH dot = CreateSolidBrush(i == 6 ? RGB(125,240,180) : RGB(75,195,220));
        HGDIOBJ od = SelectObject(dc, dot);
        Ellipse(dc, 31*SCALE, y + 5*SCALE, 35*SCALE, y + 9*SCALE);
        SelectObject(dc, od);
        DeleteObject(dot);
        SetTextColor(dc, c);
        TextOutW(dc, 45*SCALE, y, lines[i], (int)wcslen(lines[i]));
    }

    SelectObject(dc, old);
    DeleteObject(title);
    DeleteObject(body);
}

static void Paint(HWND hwnd) {
    PAINTSTRUCT ps;
    HDC target = BeginPaint(hwnd, &ps);
    RECT rc;
    GetClientRect(hwnd, &rc);
    int w = rc.right - rc.left, h = rc.bottom - rc.top;
    if (w <= 0 || h <= 0) { EndPaint(hwnd, &ps); return; }

    /* Render at 3x resolution, then downsample for smooth circular edges. */
    HDC mem = CreateCompatibleDC(target);
    HBITMAP bmp = CreateCompatibleBitmap(target, w * SCALE, h * SCALE);
    HGDIOBJ oldBmp = SelectObject(mem, bmp);
    RECT big = {0, 0, w*SCALE, h*SCALE};
    HBRUSH key = CreateSolidBrush(RGB(1,1,1));
    FillRect(mem, &big, key);
    DeleteObject(key);

    if (g_boot) DrawBoot(mem, w, h);
    else DrawOrb(mem, w*SCALE, h*SCALE);

    SetStretchBltMode(target, HALFTONE);
    SetBrushOrgEx(target, 0, 0, NULL);
    StretchBlt(target, 0, 0, w, h, mem, 0, 0, w*SCALE, h*SCALE, SRCCOPY);

    SelectObject(mem, oldBmp);
    DeleteObject(bmp);
    DeleteDC(mem);
    EndPaint(hwnd, &ps);
}

static void FinishBoot(HWND h) {
    g_boot = FALSE;
    int x = GetSystemMetrics(SM_CXSCREEN) - ORB_SIZE - 30;
    int y = GetSystemMetrics(SM_CYSCREEN) - ORB_SIZE - 85;
    SetWindowPos(h, HWND_TOPMOST, x, y, ORB_SIZE, ORB_SIZE, SWP_NOACTIVATE);
    InvalidateRect(h, NULL, TRUE);
}

static LRESULT CALLBACK WndProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_PAINT:
        Paint(h);
        return 0;

    case WM_ERASEBKGND:
        return 1;

    case WM_TIMER:
        if (w == ANIM_TIMER) {
            if (g_boot) {
                DWORD elapsed = GetTickCount() - g_started;
                int wanted = (int)(elapsed / BOOT_STEP_MS);
                if (wanted > 7) wanted = 7;
                if (wanted > g_boot_lines) {
                    g_boot_lines = wanted;
                    PlaySoftTone(g_boot_lines == 7);
                }
                if (elapsed >= BOOT_DURATION_MS) FinishBoot(h);
            }
            InvalidateRect(h, NULL, FALSE);
        } else if (w == POLL_TIMER && !g_boot) {
            PollBackend();
            InvalidateRect(h, NULL, FALSE);
        }
        return 0;

    case WM_LBUTTONDOWN:
        if (!g_boot) {
            g_drag = TRUE;
            g_drag_moved = FALSE;
            SetCapture(h);
            g_drag_offset.x = GET_X_LPARAM(l);
            g_drag_offset.y = GET_Y_LPARAM(l);
            GetCursorPos(&g_drag_start);
        }
        return 0;

    case WM_MOUSEMOVE:
        if (g_drag && (w & MK_LBUTTON)) {
            POINT p;
            GetCursorPos(&p);
            if (abs(p.x - g_drag_start.x) > 4 || abs(p.y - g_drag_start.y) > 4)
                g_drag_moved = TRUE;
            SetWindowPos(h, HWND_TOPMOST, p.x - g_drag_offset.x, p.y - g_drag_offset.y,
                ORB_SIZE, ORB_SIZE, SWP_NOACTIVATE);
        }
        return 0;

    case WM_LBUTTONUP:
        if (g_drag) {
            g_drag = FALSE;
            ReleaseCapture();
            if (!g_drag_moved) SendToggle();
        }
        return 0;

    case WM_DESTROY:
        if (g_socket != INVALID_SOCKET) closesocket(g_socket);
        KillTimer(h, ANIM_TIMER);
        KillTimer(h, POLL_TIMER);
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, PWSTR cmd, int show) {
    (void)prev; (void)cmd; (void)show;
    WSADATA wd;
    if (WSAStartup(MAKEWORD(2,2), &wd)) return 1;
    g_started = GetTickCount();

    WNDCLASSEXW wc = {0};
    wc.cbSize = sizeof(wc);
    wc.hInstance = inst;
    wc.lpfnWndProc = WndProc;
    wc.lpszClassName = L"JARVIS_NATIVE_OVERLAY";
    wc.hCursor = LoadCursor(NULL, IDC_HAND);
    if (!RegisterClassExW(&wc)) return 2;

    int w = 640, h = 260;
    HWND win = CreateWindowExW(WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW,
        wc.lpszClassName, L"J.A.R.V.I.S.", WS_POPUP,
        (GetSystemMetrics(SM_CXSCREEN)-w)/2,
        (GetSystemMetrics(SM_CYSCREEN)-h)/2,
        w, h, NULL, NULL, inst, NULL);
    if (!win) return 3;

    SetLayeredWindowAttributes(win, RGB(1,1,1), 0, LWA_COLORKEY);
    ShowWindow(win, SW_SHOWNOACTIVATE);
    SetTimer(win, ANIM_TIMER, ANIM_MS, NULL);
    SetTimer(win, POLL_TIMER, POLL_MS, NULL);

    MSG msg;
    while (GetMessageW(&msg, NULL, 0, 0) > 0) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    WSACleanup();
    return (int)msg.wParam;
}
