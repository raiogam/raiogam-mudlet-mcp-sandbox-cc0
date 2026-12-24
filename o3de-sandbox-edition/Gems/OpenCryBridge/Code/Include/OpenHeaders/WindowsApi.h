/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* The Windows headers in an order that compiles. Empty elsewhere. Include it in .c or .cpp files only. */
#pragma once

#if defined(_WIN32)
#ifndef NOMINMAX
#define NOMINMAX
#endif
/* winsock2.h must come before windows.h, which pulls in windef.h, winbase.h, wingdi.h and winuser.h. */
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <commdlg.h>
#include <mmsystem.h>
#include <rpc.h>
#include <shellapi.h>
#include <shlobj.h>
#include <zmouse.h>
/* Graphics, input and audio */
#include <d3d11.h>
#include <d3d9.h>
#include <dxgi.h>
#include <audioclient.h>
#include <dsound.h>
#include <xinput.h>
#endif
