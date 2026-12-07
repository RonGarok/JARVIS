#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windowsx.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
#pragma comment(lib, "Ws2_32.lib")
#define PORT 47831
#define TIMER_ID 1
#define TIMER_MS 450
#define BOOT_MS 3600
#define ORB_SIZE 92
static HWND g_hwnd;
static SOCKET g_socket = INVALID_SOCKET;
static BOOL g_boot = TRUE, g_drag = FALSE, g_drag_moved = FALSE, g_mic_enabled = TRUE;
static POINT g_drag_offset = {0,0}, g_drag_start = {0,0};
static int g_boot_lines = 0;
static COLORREF g_state_color = RGB(65,170,210);
static DWORD g_started;

static BOOL ConnectBackend(void) {
    if (g_socket != INVALID_SOCKET) return TRUE;
    SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s == INVALID_SOCKET) return FALSE;
    struct sockaddr_in a; ZeroMemory(&a,sizeof(a));
    a.sin_family=AF_INET; a.sin_port=htons(PORT); inet_pton(AF_INET,"127.0.0.1",&a.sin_addr);
    u_long nb=1; ioctlsocket(s,FIONBIO,&nb); connect(s,(struct sockaddr*)&a,sizeof(a));
    fd_set wf; FD_ZERO(&wf); FD_SET(s,&wf); struct timeval tv={0,100000};
    int ready=select(0,NULL,&wf,NULL,&tv), err=1, len=sizeof(err);
    if(ready<=0 || getsockopt(s,SOL_SOCKET,SO_ERROR,(char*)&err,&len)!=0 || err!=0){closesocket(s);return FALSE;}
    nb=0; ioctlsocket(s,FIONBIO,&nb); DWORD timeout=120;
    setsockopt(s,SOL_SOCKET,SO_RCVTIMEO,(const char*)&timeout,sizeof(timeout));
    setsockopt(s,SOL_SOCKET,SO_SNDTIMEO,(const char*)&timeout,sizeof(timeout));
    g_socket=s; return TRUE;
}
static void PollBackend(void) {
    if(!ConnectBackend()) return;
    if(send(g_socket,"GET\n",4,0)<=0){closesocket(g_socket);g_socket=INVALID_SOCKET;return;}
    char b[128]={0}; int n=recv(g_socket,b,127,0);
    if(n<=0){closesocket(g_socket);g_socket=INVALID_SOCKET;return;} b[n]=0;
    if(!strncmp(b,"listening",9)) g_state_color=RGB(72,220,245);
    else if(!strncmp(b,"processing",10)||!strncmp(b,"thinking",8)) g_state_color=RGB(255,190,85);
    else if(!strncmp(b,"speaking",8)) g_state_color=RGB(105,235,155);
    else if(!strncmp(b,"error",5)) g_state_color=RGB(255,85,105);
    else g_state_color=g_mic_enabled?RGB(65,170,210):RGB(95,105,115);
    char *m=strchr(b,'|'); if(m) g_mic_enabled=(m[1]=='1');
    InvalidateRect(g_hwnd,NULL,TRUE);
}
static void SendToggle(void) {
    if(!ConnectBackend()) return;
    if(send(g_socket,"TOGGLE\n",7,0)<=0){closesocket(g_socket);g_socket=INVALID_SOCKET;}
}
static void Txt(HDC dc,int x,int y,const wchar_t *s,COLORREF c){SetTextColor(dc,c);TextOutW(dc,x,y,s,(int)wcslen(s));}
static void Paint(HWND hwnd) {
    PAINTSTRUCT ps; HDC dc=BeginPaint(hwnd,&ps); RECT r; GetClientRect(hwnd,&r);
    HBRUSH key=CreateSolidBrush(RGB(1,1,1)); FillRect(dc,&r,key); DeleteObject(key);
    SetBkMode(dc,TRANSPARENT);
    if(g_boot){
        HBRUSH bg=CreateSolidBrush(RGB(3,9,16));FillRect(dc,&r,bg);DeleteObject(bg);
        Txt(dc,24,22,L"J.A.R.V.I.S.  /  SÉQUENCE DE DÉMARRAGE",RGB(95,220,245));
        if(g_boot_lines>=1)Txt(dc,24,58,L"[BOOT] Initialisation de J.A.R.V.I.S.",RGB(160,205,220));
        if(g_boot_lines>=2)Txt(dc,24,82,L"[OK] Chargement du noyau Python",RGB(160,205,220));
        if(g_boot_lines>=3)Txt(dc,24,106,L"[OK] Détecteur local Hey JARVIS",RGB(160,205,220));
        if(g_boot_lines>=4)Txt(dc,24,130,L"[NET] Connexion aux services IA",RGB(255,195,100));
        if(g_boot_lines>=5)Txt(dc,24,154,L"[OK] Synthèse vocale française",RGB(160,205,220));
        if(g_boot_lines>=6)Txt(dc,24,178,L"[SYS] Initialisation du microphone",RGB(160,205,220));
        if(g_boot_lines>=7)Txt(dc,24,218,L"[READY] Passage en mode discret",RGB(110,235,160));
        RECT bar={24,250,r.right-24,253};HBRUSH tr=CreateSolidBrush(RGB(20,45,58));FillRect(dc,&bar,tr);DeleteObject(tr);
        int p=(int)((GetTickCount()-g_started)*(r.right-48)/BOOT_MS);if(p>r.right-48)p=r.right-48;
        RECT f={24,250,24+p,253};HBRUSH cy=CreateSolidBrush(RGB(75,220,245));FillRect(dc,&f,cy);DeleteObject(cy);
    }else{
        HBRUSH outer=CreateSolidBrush(RGB(7,20,31));HPEN pen=CreatePen(PS_SOLID,2,g_state_color);
        HGDIOBJ ob=SelectObject(dc,outer),op=SelectObject(dc,pen);Ellipse(dc,7,7,ORB_SIZE-7,ORB_SIZE-7);
        SelectObject(dc,ob);SelectObject(dc,op);DeleteObject(outer);DeleteObject(pen);
        HPEN ring=CreatePen(PS_SOLID,1,g_state_color);HGDIOBJ old=SelectObject(dc,ring),h=SelectObject(dc,GetStockObject(HOLLOW_BRUSH));
        Ellipse(dc,16,16,ORB_SIZE-16,ORB_SIZE-16);SelectObject(dc,old);SelectObject(dc,h);DeleteObject(ring);
        HBRUSH core=CreateSolidBrush(g_state_color);HPEN cp=CreatePen(PS_SOLID,1,g_state_color);
        old=SelectObject(dc,core);HGDIOBJ oc=SelectObject(dc,cp);Ellipse(dc,36,36,ORB_SIZE-36,ORB_SIZE-36);
        SelectObject(dc,old);SelectObject(dc,oc);DeleteObject(core);DeleteObject(cp);
    }
    EndPaint(hwnd,&ps);
}
static LRESULT CALLBACK WndProc(HWND h,UINT m,WPARAM w,LPARAM l){
    switch(m){
    case WM_PAINT:Paint(h);return 0;
    case WM_TIMER:
        if(g_boot && g_boot_lines<7){g_boot_lines++;InvalidateRect(h,NULL,TRUE);return 0;}
        if(g_boot && GetTickCount()-g_started>=BOOT_MS){
            g_boot=FALSE;SetWindowPos(h,HWND_TOPMOST,GetSystemMetrics(SM_CXSCREEN)-ORB_SIZE-28,GetSystemMetrics(SM_CYSCREEN)-ORB_SIZE-90,ORB_SIZE,ORB_SIZE,SWP_NOACTIVATE);
            SetLayeredWindowAttributes(h,RGB(1,1,1),0,LWA_COLORKEY);InvalidateRect(h,NULL,TRUE);
        }else if(!g_boot)PollBackend();return 0;
    case WM_LBUTTONDOWN:if(!g_boot){g_drag=TRUE;g_drag_moved=FALSE;SetCapture(h);g_drag_offset.x=GET_X_LPARAM(l);g_drag_offset.y=GET_Y_LPARAM(l);GetCursorPos(&g_drag_start);}return 0;
    case WM_MOUSEMOVE:if(g_drag&&(w&MK_LBUTTON)){POINT p;GetCursorPos(&p);if(abs(p.x-g_drag_start.x)>4 || abs(p.y-g_drag_start.y)>4) g_drag_moved=TRUE;SetWindowPos(h,HWND_TOPMOST,p.x-g_drag_offset.x,p.y-g_drag_offset.y,ORB_SIZE,ORB_SIZE,SWP_NOACTIVATE);}return 0;
    case WM_LBUTTONUP:if(g_drag){g_drag=FALSE;ReleaseCapture();if(!g_drag_moved)SendToggle();}return 0;
    case WM_DESTROY:if(g_socket!=INVALID_SOCKET)closesocket(g_socket);PostQuitMessage(0);return 0;
    }return DefWindowProcW(h,m,w,l);
}
int WINAPI wWinMain(HINSTANCE inst,HINSTANCE prev,PWSTR cmd,int show){
    (void)prev;(void)cmd;(void)show;WSADATA wd;if(WSAStartup(MAKEWORD(2,2),&wd))return 1;g_started=GetTickCount();
    WNDCLASSEXW wc={0};wc.cbSize=sizeof(wc);wc.hInstance=inst;wc.lpfnWndProc=WndProc;wc.lpszClassName=L"JARVIS_NATIVE_OVERLAY";wc.hCursor=LoadCursor(NULL,IDC_HAND);
    if(!RegisterClassExW(&wc))return 2;
    int w=560,h=300;HWND win=CreateWindowExW(WS_EX_LAYERED|WS_EX_TOPMOST|WS_EX_TOOLWINDOW,wc.lpszClassName,L"J.A.R.V.I.S.",WS_POPUP,(GetSystemMetrics(SM_CXSCREEN)-w)/2,(GetSystemMetrics(SM_CYSCREEN)-h)/2,w,h,NULL,NULL,inst,NULL);
    if(!win)return 3;SetLayeredWindowAttributes(win,RGB(1,1,1),0,LWA_COLORKEY);ShowWindow(win,SW_SHOWNOACTIVATE);SetTimer(win,TIMER_ID,TIMER_MS,NULL);
    MSG msg;while(GetMessageW(&msg,NULL,0,0)>0){TranslateMessage(&msg);DispatchMessageW(&msg);}WSACleanup();return (int)msg.wParam;
}