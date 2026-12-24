/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/*
 * What the build machine can compile against. The answers are fixed when this library is built.
 * To test for a header in your own code, include OpenHeaders/Detect.h instead.
 */
#pragma once

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum OpenHeadersKind
{
    OPENHEADERS_KIND_STD,    /* ISO C */
    OPENHEADERS_KIND_POSIX,  /* Unix system header */
    OPENHEADERS_KIND_WIN,    /* Windows SDK */
    OPENHEADERS_KIND_OPEN,   /* open source, permissive or weak copyleft */
    OPENHEADERS_KIND_GPL,    /* open source, strong copyleft: check before shipping */
    OPENHEADERS_KIND_VENDOR, /* closed or restricted SDK */
    OPENHEADERS_KIND_NONE    /* not a C library: see note */
} OpenHeadersKind;

typedef struct OpenHeadersEntry
{
    const char* requested; /* the name people look for */
    const char* header;    /* the name to #include, or "" when there is none */
    const char* license;
    const char* vcpkg; /* package names, or "" */
    const char* apt;
    const char* note;
    OpenHeadersKind kind;
    int available;
} OpenHeadersEntry;

size_t OpenHeaders_Count(void);
/* Returns NULL past the end. */
const OpenHeadersEntry* OpenHeaders_At(size_t index);
/* Finds an entry by requested or real name. Returns NULL when unknown. */
const OpenHeadersEntry* OpenHeaders_Find(const char* name);

#ifdef __cplusplus
}
#endif
