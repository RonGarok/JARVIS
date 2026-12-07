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
#define POLL_MS 350
#define SCALE 2
#define ORB_SIZE 196
#define BOOT_WIDTH 1060
#define BOOT_HEIGHT 780
#define BOOT_MAX_LINES 20
#define PANEL_WIDTH 440
#define PANEL_HEIGHT 560
#define ID_COMMAND 101
#define ID_RUN 102

typedef struct {
    wchar_t text[160];
    BOOL warning;
} BootLine;

static SOCKET g_socket = INVALID_SOCKET;
static HWND g_window = NULL, g_panel = NULL;
static HWND g_command_edit = NULL, g_shell_output = NULL;
static WNDPROC g_old_edit_proc = NULL;
static HBRUSH g_panel_brush = NULL;
static wchar_t g_metrics[256] = L"N/D;N/D;N/D;N/D;N/D;N/D";
static wchar_t g_shell_text[1300] = L"Console PowerShell prête. Commandes exécutées sans élévation.";
static wchar_t g_panel_logs[10][160];
static int g_panel_log_count = 0;
static BOOL g_boot = TRUE, g_drag = FALSE, g_drag_moved = FALSE;
static BOOL g_mic_enabled = FALSE, g_bridge_seen = FALSE, g_boot_message_seen = FALSE;
static POINT g_drag_offset = {0,0}, g_drag_start = {0,0};
static int g_boot_lines = 0;
static BootLine g_log[BOOT_MAX_LINES];
static COLORREF g_state_color = RGB(65,190,225);
static DWORD g_started;
static char g_last_backend[96] = "";

static DWORD WINAPI ToneThread(LPVOID arg) {
    Beep((DWORD)(ULONG_PTR)arg, 32);
    return 0;
}

static void PlaySoftTone(BOOL ready) {
    HANDLE thread = CreateThread(NULL, 0, ToneThread,
        (LPVOID)(ULONG_PTR)(ready ? 980 : 680), 0, NULL);
    if (thread) CloseHandle(thread);
}

static void AddPanelLog(const wchar_t *text) {
    if (g_panel_log_count < 10) {
        wcsncpy_s(g_panel_logs[g_panel_log_count], 160, text, _TRUNCATE);
        ++g_panel_log_count;
    } else {
        for (int i = 1; i < 10; ++i)
            wcsncpy_s(g_panel_logs[i-1], 160, g_panel_logs[i], _TRUNCATE);
        wcsncpy_s(g_panel_logs[9], 160, text, _TRUNCATE);
    }
    if (g_panel) InvalidateRect(g_panel, NULL, FALSE);
}

static void AddBootLine(const wchar_t *text, BOOL warning) {
    AddPanelLog(text);
    if (!g_boot || g_boot_lines >= BOOT_MAX_LINES) return;
    wcsncpy_s(g_log[g_boot_lines].text, 160, text, _TRUNCATE);
    g_log[g_boot_lines].warning = warning;
    ++g_boot_lines;
    PlaySoftTone(!warning && g_boot_lines >= 6);
    if (g_window) InvalidateRect(g_window, NULL, FALSE);
}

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
    DWORD timeout = 1000;
    setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, (const char*)&timeout, sizeof(timeout));
    setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, (const char*)&timeout, sizeof(timeout));

    wchar_t token_w[160] = {0};
    DWORD token_len = GetEnvironmentVariableW(L"JARVIS_BRIDGE_TOKEN", token_w, 160);
    if (token_len == 0 || token_len >= 160) {
        closesocket(s);
        return FALSE;
    }
    char token[512] = {0};
    if (!WideCharToMultiByte(CP_UTF8, 0, token_w, -1, token, sizeof(token), NULL, NULL)) {
        closesocket(s);
        return FALSE;
    }
    char auth[600];
    snprintf(auth, sizeof(auth), "AUTH|%s\n", token);
    if (send(s, auth, (int)strlen(auth), 0) <= 0) {
        closesocket(s);
        return FALSE;
    }
    char auth_reply[32] = {0};
    int auth_bytes = recv(s, auth_reply, sizeof(auth_reply)-1, 0);
    if (auth_bytes <= 0 || strncmp(auth_reply, "AUTH_OK", 7) != 0) {
        closesocket(s);
        return FALSE;
    }
    g_socket = s;
    AddBootLine(L"> Backend Python connecté", FALSE);
    return TRUE;
}

static void PollBackend(void) {
    if (!ConnectBackend()) return;
    if (send(g_socket, "GET\n", 4, 0) <= 0) {
        closesocket(g_socket);
        g_socket = INVALID_SOCKET;
        return;
    }

    char b[8192] = {0};
    int n = recv(g_socket, b, 8191, 0);
    if (n <= 0) {
        closesocket(g_socket);
        g_socket = INVALID_SOCKET;
        return;
    }
    b[n] = 0;

    char *sep = strchr(b, '|');
    char *boot_message = NULL, *metrics_field = NULL, *shell_field = NULL;
    if (sep) {
        *sep = 0;
        g_mic_enabled = (sep[1] == '1');
        char *second = strchr(sep + 1, '|');
        if (second) {
            *second = 0;
            boot_message = second + 1;
            char *third = strchr(boot_message, '|');
            if (third) {
                *third = 0;
                metrics_field = third + 1;
                char *fourth = strchr(metrics_field, '|');
                if (fourth) {
                    *fourth = 0;
                    shell_field = fourth + 1;
                }
            }
        }
    }
    if (boot_message && *boot_message) {
        wchar_t converted[160] = {0}, line[160] = {0};
        char *endline = strpbrk(boot_message, "\r\n");
        if (endline) *endline = 0;
        MultiByteToWideChar(CP_UTF8, 0, boot_message, -1, converted, 155);
        swprintf_s(line, 160, L"> %s", converted);
        if (strstr(boot_message, "Bienvenue :") || strstr(boot_message, "OpenRouter ERREUR"))
            g_boot_message_seen = TRUE;
        if (g_boot) AddBootLine(line, FALSE);
        else AddPanelLog(line);
    }
    if (metrics_field) {
        MultiByteToWideChar(CP_UTF8, 0, metrics_field, -1, g_metrics, 255);
        if (g_panel) InvalidateRect(g_panel, NULL, FALSE);
    }
    if (shell_field && *shell_field) {
        MultiByteToWideChar(CP_UTF8, 0, shell_field, -1, g_shell_text, 1299);
        if (g_shell_output) SetWindowTextW(g_shell_output, g_shell_text);
    }

    if (!strcmp(b, "listening")) g_state_color = RGB(72,220,245);
    else if (!strcmp(b, "processing") || !strcmp(b, "thinking")) g_state_color = RGB(255,190,105);
    else if (!strcmp(b, "speaking")) g_state_color = RGB(105,235,165);
    else if (!strcmp(b, "error")) g_state_color = RGB(255,100,115);
    else g_state_color = g_mic_enabled ? RGB(65,190,225) : RGB(115,130,145);

    char snapshot[96];
    snprintf(snapshot, sizeof(snapshot), "state=%s  mic=%s", b,
        g_mic_enabled ? "ON" : "OFF");
    if (strcmp(snapshot, g_last_backend) != 0) {
        strncpy_s(g_last_backend, sizeof(g_last_backend), snapshot, _TRUNCATE);
        if (!g_bridge_seen) {
            g_bridge_seen = TRUE;
            wchar_t line[160];
            swprintf_s(line, 160, L"> Communication avec le moteur vocal établie");
            AddBootLine(line, FALSE);
        } else if (g_boot && g_boot_lines < BOOT_MAX_LINES) {
            wchar_t line[160];
            swprintf_s(line, 160, L"> État de JARVIS actualisé");
            AddBootLine(line, FALSE);
        }
    }
}

static BOOL IsRiskyCommand(wchar_t *command) {
    wchar_t lower[1300];
    wcsncpy_s(lower, 1300, command, _TRUNCATE);
    CharLowerBuffW(lower, (DWORD)wcslen(lower));
    const wchar_t *tokens[] = {
        L"remove-item", L"clear-content", L"set-content", L"move-item", L"rename-item",\n        L" del ", L"del ", L"erase ", L"format ", L"clear-disk",
        L"shutdown", L"restart-computer", L"stop-computer", L"stop-process",
        L"taskkill", L"reg delete", L"set-executionpolicy", L"diskpart",\n        L"stop-service", L"set-service", L"set-itemproperty", L"new-item",
        L"rmdir", L"rd /s", L"cipher /w", L"bcdedit", L"manage-bde"
    };
    for (int i = 0; i < (int)(sizeof(tokens)/sizeof(tokens[0])); ++i)
        if (wcsstr(lower, tokens[i])) return TRUE;
    return FALSE;
}

static void SendShellCommand(void) {
    if (!g_command_edit) return;
    wchar_t wide[1300] = {0};
    GetWindowTextW(g_command_edit, wide, 1299);
    if (!wide[0]) return;
    if (IsRiskyCommand(wide)) {
        int answer = MessageBoxW(g_panel,
            L"Cette commande semble modifier ou supprimer des éléments système. "
            L"Elle sera exécutée avec les droits de ton compte Windows, sans élévation. Continuer ?",
            L"JARVIS — confirmation PowerShell", MB_ICONWARNING | MB_YESNO | MB_DEFBUTTON2);
        if (answer != IDYES) return;
    }
    char utf8[4096] = {0};
    WideCharToMultiByte(CP_UTF8, 0, wide, -1, utf8, sizeof(utf8), NULL, NULL);
    if (!ConnectBackend()) {
        SetWindowTextW(g_shell_output, L"Backend JARVIS indisponible.");
        return;
    }
    char packet[4200];
    snprintf(packet, sizeof(packet), "RUN|%s\n", utf8);
    if (send(g_socket, packet, (int)strlen(packet), 0) <= 0) {
        closesocket(g_socket);
        g_socket = INVALID_SOCKET;
        SetWindowTextW(g_shell_output, L"Échec de l'envoi au backend.");
        return;
    }
    SetWindowTextW(g_shell_output, L"Commande envoyée à PowerShell…");
    SetWindowTextW(g_command_edit, L"");
}

static void SendToggle(void) {
    if (!ConnectBackend()) return;
    if (send(g_socket, "TOGGLE\n", 7, 0) <= 0) {
        closesocket(g_socket);
        g_socket = INVALID_SOCKET;
    }
}

static COLORREF ScaleColor(COLORREF c, float k) {
    int r = (int)(GetRValue(c) * k);
    int g = (int)(GetGValue(c) * k);
    int b = (int)(GetBValue(c) * k);
    if (r > 255) r = 255;
    if (g > 255) g = 255;
    if (b > 255) b = 255;
    return RGB(r, g, b);
}

static void DrawArc(HDC dc, int cx, int cy, int radius, float start, float sweep,
                    COLORREF color, int thickness) {
    POINT pts[193];
    const int count = 192;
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
    float breathe = 0.5f + 0.5f * sinf(t * 1.35f);
    float pulse = 0.90f + 0.10f * breathe;
    COLORREF glow = g_state_color;

    /* Several fine circular traces, drawn at 4x resolution and alpha-composited. */
    HPEN ring = CreatePen(PS_SOLID, 1*u, ScaleColor(glow, 0.22f + 0.12f * breathe));
    HGDIOBJ oldPen = SelectObject(dc, ring);
    HGDIOBJ oldBrush = SelectObject(dc, GetStockObject(HOLLOW_BRUSH));
    Ellipse(dc, cx - 76*u, cy - 76*u, cx + 76*u, cy + 76*u);
    Ellipse(dc, cx - 57*u, cy - 57*u, cx + 57*u, cy + 57*u);
    Ellipse(dc, cx - 34*u, cy - 34*u, cx + 34*u, cy + 34*u);
    SelectObject(dc, oldPen);
    SelectObject(dc, oldBrush);
    DeleteObject(ring);

    DrawArc(dc, cx, cy, 70*u, t * 31.0f, 112.0f, ScaleColor(glow, 0.98f), 2*u);
    DrawArc(dc, cx, cy, 70*u, -t * 23.0f + 152.0f, 68.0f, ScaleColor(glow, 0.66f), 2*u);
    DrawArc(dc, cx, cy, 47*u, t * 44.0f + 25.0f, 82.0f, ScaleColor(glow, 0.82f), 2*u);
    DrawArc(dc, cx, cy, 83*u, -t * 13.0f + 208.0f, 34.0f, ScaleColor(glow, 0.40f), 1*u);

    int core = (int)(13.0f * pulse * u);
    HBRUSH coreBrush = CreateSolidBrush(ScaleColor(glow, 0.24f + 0.13f * breathe));
    HPEN corePen = CreatePen(PS_SOLID, 1*u, ScaleColor(glow, 0.96f));
    HGDIOBJ op = SelectObject(dc, corePen);
    HGDIOBJ ob = SelectObject(dc, coreBrush);
    Ellipse(dc, cx - core, cy - core, cx + core, cy + core);
    SelectObject(dc, op);
    SelectObject(dc, ob);
    DeleteObject(corePen);
    DeleteObject(coreBrush);

    for (int i = 0; i < 3; ++i) {
        float a = t * (i == 1 ? -0.34f : 0.26f) + i * 2.0943951f;
        int x = cx + (int)(cosf(a) * 70.0f * u);
        int y = cy + (int)(sinf(a) * 70.0f * u);
        int r = (i == 0) ? 2*u : 1*u;
        HBRUSH dot = CreateSolidBrush(ScaleColor(glow, 0.95f));
        HGDIOBJ od = SelectObject(dc, dot);
        Ellipse(dc, x-r, y-r, x+r+1, y+r+1);
        SelectObject(dc, od);
        DeleteObject(dot);
    }
}

static void DrawBoot(HDC dc, int w, int h) {
    int ox = ((w / SCALE) - BOOT_WIDTH) / 2;
    int oy = ((h / SCALE) - BOOT_HEIGHT) / 2;
    if (ox < 24) ox = 24;
    if (oy < 18) oy = 18;
    ox *= SCALE; oy *= SCALE;
    HFONT title = CreateFontW(-38*SCALE, 0, 0, 0, FW_LIGHT, FALSE, FALSE, FALSE,
        DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY,
        DEFAULT_PITCH | FF_DONTCARE, L"Segoe UI Light");
    HFONT subtitle = CreateFontW(-16*SCALE, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE,
        DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY,
        DEFAULT_PITCH | FF_DONTCARE, L"Segoe UI");
    HFONT mono = CreateFontW(-23*SCALE, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE,
        DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY,
        FIXED_PITCH | FF_MODERN, L"Cascadia Mono");

    SetBkMode(dc, TRANSPARENT);
    HGDIOBJ old = SelectObject(dc, title);
    SetTextColor(dc, RGB(125,230,248));
    TextOutW(dc, ox + 54*SCALE, oy + 38*SCALE, L"J.A.R.V.I.S.", 12);

    SelectObject(dc, subtitle);
    SetTextColor(dc, RGB(130,165,180));
    TextOutW(dc, ox + 57*SCALE, oy + 88*SCALE,
        L"NATIVE RUNTIME  /  INITIALISATION EN COURS", 43);

    SelectObject(dc, mono);
    for (int i = 0; i < g_boot_lines; ++i) {
        int y = oy + (145 + i * 30) * SCALE;
        SetTextColor(dc, g_log[i].warning ? RGB(255,170,105) : RGB(155,215,225));
        TextOutW(dc, ox + 58*SCALE, y, g_log[i].text, (int)wcslen(g_log[i].text));
    }

    SelectObject(dc, old);
    DeleteObject(title);
    DeleteObject(subtitle);
    DeleteObject(mono);
}

/* Render into a 2x 32-bit DIB, then downsample while preserving per-pixel alpha.
   This avoids the dark rectangular halo caused by color-key StretchBlt. */
static HBITMAP CreateDib(int width, int height, void **bits) {
    BITMAPINFO bmi;
    ZeroMemory(&bmi, sizeof(bmi));
    bmi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bmi.bmiHeader.biWidth = width;
    bmi.bmiHeader.biHeight = -height;
    bmi.bmiHeader.biPlanes = 1;
    bmi.bmiHeader.biBitCount = 32;
    bmi.bmiHeader.biCompression = BI_RGB;
    return CreateDIBSection(NULL, &bmi, DIB_RGB_COLORS, bits, NULL, 0);
}

static void RenderLayered(HWND hwnd) {
    RECT wr;
    GetWindowRect(hwnd, &wr);
    int w = wr.right - wr.left, h = wr.bottom - wr.top;
    if (w <= 0 || h <= 0) return;

    void *hiBits = NULL, *outBits = NULL;
    HBITMAP hiBmp = CreateDib(w*SCALE, h*SCALE, &hiBits);
    HBITMAP outBmp = CreateDib(w, h, &outBits);
    if (!hiBmp || !outBmp || !hiBits || !outBits) {
        if (hiBmp) DeleteObject(hiBmp);
        if (outBmp) DeleteObject(outBmp);
        return;
    }

    HDC hiDC = CreateCompatibleDC(NULL);
    HDC outDC = CreateCompatibleDC(NULL);
    HGDIOBJ oldHi = SelectObject(hiDC, hiBmp);
    HGDIOBJ oldOut = SelectObject(outDC, outBmp);

    RECT full = {0, 0, w*SCALE, h*SCALE};
    HBRUSH black = CreateSolidBrush(RGB(0,0,0));
    FillRect(hiDC, &full, black);
    DeleteObject(black);

    if (g_boot) DrawBoot(hiDC, w*SCALE, h*SCALE);
    else DrawOrb(hiDC, w*SCALE, h*SCALE);

    unsigned char *src = (unsigned char*)hiBits;
    unsigned char *dst = (unsigned char*)outBits;
    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            unsigned int sb=0, sg=0, sr=0, sa=0;
            for (int yy = 0; yy < SCALE; ++yy) {
                for (int xx = 0; xx < SCALE; ++xx) {
                    size_t p = ((size_t)(y*SCALE+yy)*(size_t)(w*SCALE)+(size_t)(x*SCALE+xx))*4;
                    unsigned int b=src[p], g=src[p+1], r=src[p+2];
                    sb += b; sg += g; sr += r;
                    unsigned int peak = r > g ? (r > b ? r : b) : (g > b ? g : b);
                    if (g_boot) {
                        unsigned int coverage = peak;
                        sa += 148u + (coverage * 107u) / 255u;
                    } else {
                        sa += peak;
                    }
                }
            }
            size_t q = ((size_t)y*(size_t)w+(size_t)x)*4;
            dst[q]   = (unsigned char)(sb/(SCALE*SCALE));
            dst[q+1] = (unsigned char)(sg/(SCALE*SCALE));
            dst[q+2] = (unsigned char)(sr/(SCALE*SCALE));
            dst[q+3] = (unsigned char)(sa/(SCALE*SCALE));
        }
    }

    POINT dstPos = {wr.left, wr.top}, srcPos = {0,0};
    SIZE size = {w,h};
    BLENDFUNCTION blend = {AC_SRC_OVER, 0, 255, AC_SRC_ALPHA};
    HDC screen = GetDC(NULL);
    UpdateLayeredWindow(hwnd, screen, &dstPos, &size, outDC, &srcPos, 0, &blend, ULW_ALPHA);
    ReleaseDC(NULL, screen);

    SelectObject(hiDC, oldHi);
    SelectObject(outDC, oldOut);
    DeleteDC(hiDC);
    DeleteDC(outDC);
    DeleteObject(hiBmp);
    DeleteObject(outBmp);
}

static void Paint(HWND hwnd) {
    PAINTSTRUCT ps;
    BeginPaint(hwnd, &ps);
    EndPaint(hwnd, &ps);
    RenderLayered(hwnd);
}

static void FinishBoot(HWND h) {
    g_boot = FALSE;
    int x = GetSystemMetrics(SM_CXSCREEN) - ORB_SIZE - 36;
    int y = GetSystemMetrics(SM_CYSCREEN) - ORB_SIZE - 92;
    if (GetSystemMetrics(SM_CYSCREEN) < PANEL_HEIGHT + ORB_SIZE + 50) x = 36;
    SetWindowPos(h, HWND_TOPMOST, x, y, ORB_SIZE, ORB_SIZE, SWP_NOACTIVATE);
    if (g_panel) ShowWindow(g_panel, SW_SHOWNOACTIVATE);
    InvalidateRect(h, NULL, FALSE);
}

static void DrawPanel(HWND h) {
    PAINTSTRUCT ps;
    HDC dc = BeginPaint(h, &ps);
    RECT rc;
    GetClientRect(h, &rc);
    FillRect(dc, &rc, g_panel_brush ? g_panel_brush : (HBRUSH)GetStockObject(BLACK_BRUSH));
    SetBkMode(dc, TRANSPARENT);
    HFONT title = CreateFontW(-25,0,0,0,FW_SEMIBOLD,FALSE,FALSE,FALSE,DEFAULT_CHARSET,
        OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,CLEARTYPE_QUALITY,DEFAULT_PITCH,L"Segoe UI");
    HFONT normal = CreateFontW(-16,0,0,0,FW_NORMAL,FALSE,FALSE,FALSE,DEFAULT_CHARSET,
        OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,CLEARTYPE_QUALITY,DEFAULT_PITCH,L"Segoe UI");
    HFONT mono = CreateFontW(-14,0,0,0,FW_NORMAL,FALSE,FALSE,FALSE,DEFAULT_CHARSET,
        OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,CLEARTYPE_QUALITY,FIXED_PITCH,L"Cascadia Mono");
    HGDIOBJ old = SelectObject(dc, title);
    SetTextColor(dc, RGB(125,230,248));
    TextOutW(dc, 20, 16, L"J.A.R.V.I.S.  /  SYSTEM MONITOR", 31);
    SelectObject(dc, normal);
    SetTextColor(dc, RGB(135,165,180));
    TextOutW(dc, 20, 52, L"RESSOURCES EN TEMPS RÉEL", 25);

    wchar_t values[6][64] = {{0}};
    wchar_t temp[256];
    wcsncpy_s(temp, 256, g_metrics, _TRUNCATE);
    wchar_t *context = NULL;
    wchar_t *part = wcstok_s(temp, L";", &context);
    for (int i = 0; i < 6 && part; ++i) {
        wcsncpy_s(values[i], 64, part, _TRUNCATE);
        part = wcstok_s(NULL, L";", &context);
    }
    const wchar_t *labels[] = {L"CPU", L"GPU", L"RAM", L"DISQUE", L"RÉSEAU ↓", L"RÉSEAU ↑"};
    const int ys[] = {88, 140, 192, 244, 296, 322};
    for (int i = 0; i < 6; ++i) {
        SetTextColor(dc, RGB(185,205,215));
        TextOutW(dc, 22, ys[i], labels[i], (int)wcslen(labels[i]));
        SetTextColor(dc, RGB(110,220,238));
        TextOutW(dc, 145, ys[i], values[i], (int)wcslen(values[i]));
        if (i < 4) {
            RECT bar = {220, ys[i]+3, 405, ys[i]+14};
            HBRUSH bg = CreateSolidBrush(RGB(35,52,64));
            FillRect(dc, &bar, bg);
            DeleteObject(bg);
            int pct = _wtoi(values[i]);
            if (pct < 0) pct = 0; if (pct > 100) pct = 100;
            RECT fill = bar; fill.right = fill.left + (bar.right-bar.left)*pct/100;
            HBRUSH fg = CreateSolidBrush(RGB(55,165,190));
            FillRect(dc, &fill, fg);
            DeleteObject(fg);
        }
    }
    SetTextColor(dc, RGB(135,165,180));
    TextOutW(dc, 20, 365, L"JOURNAL D'ACTIVITÉ", 18);
    SetTextColor(dc, RGB(135,165,180));
    TextOutW(dc, 20, 455, L"POWERSHELL  /  COMMANDE", 23);
    SelectObject(dc, mono);
    SetTextColor(dc, RGB(165,195,205));
    int first = g_panel_log_count > 3 ? g_panel_log_count - 3 : 0;
    for (int i = first; i < g_panel_log_count; ++i)
        TextOutW(dc, 22, 390 + (i-first)*20, g_panel_logs[i],
                 (int)wcslen(g_panel_logs[i]));
    SelectObject(dc, old);
    DeleteObject(title); DeleteObject(normal); DeleteObject(mono);
    EndPaint(h, &ps);
}

static LRESULT CALLBACK CommandEditProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    if (m == WM_KEYDOWN && w == VK_RETURN) {
        SendShellCommand();
        return 0;
    }
    return CallWindowProcW(g_old_edit_proc, h, m, w, l);
}

static LRESULT CALLBACK PanelProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_CREATE:
        g_command_edit = CreateWindowExW(WS_EX_CLIENTEDGE, L"EDIT", L"",
            WS_CHILD|WS_VISIBLE|ES_AUTOHSCROLL, 18, 480, 300, 30,
            h, (HMENU)(INT_PTR)ID_COMMAND, GetModuleHandleW(NULL), NULL);
        g_old_edit_proc = (WNDPROC)SetWindowLongPtrW(g_command_edit, GWLP_WNDPROC,
            (LONG_PTR)CommandEditProc);
        CreateWindowExW(0, L"BUTTON", L"EXEC", WS_CHILD|WS_VISIBLE|BS_PUSHBUTTON,
            326, 480, 88, 30, h, (HMENU)(INT_PTR)ID_RUN, GetModuleHandleW(NULL), NULL);
        g_shell_output = CreateWindowExW(WS_EX_CLIENTEDGE, L"EDIT", g_shell_text,
            WS_CHILD|WS_VISIBLE|ES_MULTILINE|ES_READONLY|ES_AUTOVSCROLL|WS_VSCROLL|ES_NOHIDESEL,
            18, 518, 396, 38, h, NULL, GetModuleHandleW(NULL), NULL);
        return 0;
    case WM_COMMAND:
        if (LOWORD(w) == ID_RUN) {
            SendShellCommand();
            return 0;
        }
        break;
    case WM_CTLCOLORSTATIC: {
        HDC dc = (HDC)w;
        SetTextColor(dc, RGB(190,210,220));
        SetBkMode(dc, TRANSPARENT);
        return (LRESULT)g_panel_brush;
    }
    case WM_CTLCOLOREDIT: {
        HDC dc = (HDC)w;
        SetTextColor(dc, RGB(225,240,245));
        SetBkColor(dc, RGB(18,30,40));
        return (LRESULT)g_panel_brush;
    }
    case WM_PAINT:
        DrawPanel(h);
        return 0;
    case WM_ERASEBKGND:
        return 1;
    case WM_CLOSE:
        ShowWindow(h, SW_HIDE);
        return 0;
    case WM_DESTROY:
        if (g_panel_brush) DeleteObject(g_panel_brush);
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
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
            if (!g_boot) InvalidateRect(h, NULL, FALSE);
            else if (GetTickCount() - g_started >= 9000 && !g_bridge_seen) {
                AddBootLine(L"> Connexion au backend impossible  [WARN]", TRUE);
                FinishBoot(h);
            } else if (g_bridge_seen && g_boot_message_seen && GetTickCount() - g_started >= 4200) {
                FinishBoot(h);
            } else if (g_bridge_seen && GetTickCount() - g_started >= 25000 && !g_boot_message_seen) {
                AddBootLine(L"> Message de bienvenue non reçu  [WARN]", TRUE);
                FinishBoot(h);
            }
        } else if (w == POLL_TIMER) {
            PollBackend();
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
            if (abs(p.x-g_drag_start.x) > 4 || abs(p.y-g_drag_start.y) > 4)
                g_drag_moved = TRUE;
            SetWindowPos(h, HWND_TOPMOST, p.x-g_drag_offset.x, p.y-g_drag_offset.y,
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
    /* Prevent Windows from bitmap-scaling the layered overlay on high-DPI displays. */
    if (SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2))
        AddBootLine(L"> Affichage haute résolution configuré", FALSE);
    else
        AddBootLine(L"> Configuration d’affichage Windows détectée", FALSE);
    WSADATA wd;
    if (WSAStartup(MAKEWORD(2,2), &wd)) return 1;
    g_started = GetTickCount();
    AddBootLine(L"> Réseau local initialisé", FALSE);

    WNDCLASSEXW wc = {0};
    wc.cbSize = sizeof(wc);
    wc.hInstance = inst;
    wc.lpfnWndProc = WndProc;
    wc.lpszClassName = L"JARVIS_NATIVE_OVERLAY";
    wc.hCursor = LoadCursor(NULL, IDC_HAND);
    if (!RegisterClassExW(&wc)) return 2;

    WNDCLASSEXW pwc = {0};
    pwc.cbSize = sizeof(pwc);
    pwc.hInstance = inst;
    pwc.lpfnWndProc = PanelProc;
    pwc.hCursor = LoadCursor(NULL, IDC_ARROW);
    pwc.lpszClassName = L"JARVIS_SYSTEM_PANEL";
    pwc.hbrBackground = (HBRUSH)(COLOR_WINDOW+1);
    if (!RegisterClassExW(&pwc)) return 4;
    g_panel_brush = CreateSolidBrush(RGB(12,22,31));
    int panelX = GetSystemMetrics(SM_CXSCREEN) - PANEL_WIDTH - 24;
    g_panel = CreateWindowExW(WS_EX_TOPMOST | WS_EX_TOOLWINDOW,
        pwc.lpszClassName, L"JARVIS System Monitor", WS_POPUP,
        panelX, 24, PANEL_WIDTH, PANEL_HEIGHT,
        NULL, NULL, inst, NULL);
    if (!g_panel) return 5;
    HRGN panelRegion = CreateRoundRectRgn(0, 0, PANEL_WIDTH+1, PANEL_HEIGHT+1, 18, 18);
    SetWindowRgn(g_panel, panelRegion, TRUE);

    HWND win = CreateWindowExW(WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW,
        wc.lpszClassName, L"J.A.R.V.I.S.", WS_POPUP,
        0, 0,
        GetSystemMetrics(SM_CXSCREEN), GetSystemMetrics(SM_CYSCREEN),
        NULL, NULL, inst, NULL);
    if (!win) return 3;
    g_window = win;
    AddBootLine(L"> Interface native initialisée", FALSE);

    ShowWindow(win, SW_SHOWNOACTIVATE);
    SetTimer(win, ANIM_TIMER, ANIM_MS, NULL);
    SetTimer(win, POLL_TIMER, POLL_MS, NULL);
    AddBootLine(L"> Animation de l’interface lancée", FALSE);
    InvalidateRect(win, NULL, FALSE);

    MSG msg;
    while (GetMessageW(&msg, NULL, 0, 0) > 0) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    WSACleanup();
    return (int)msg.wParam;
}
