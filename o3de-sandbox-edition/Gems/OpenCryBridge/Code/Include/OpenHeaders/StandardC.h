/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* Every ISO C header the compiler has. In C++, use the <c...> headers instead of these three groups. */
#pragma once

#include <OpenHeaders/Detect.h>

#if OPENHEADERS_HAS_ASSERT_H
#include <assert.h>
#endif
#if OPENHEADERS_HAS_CTYPE_H
#include <ctype.h>
#endif
#if OPENHEADERS_HAS_ERRNO_H
#include <errno.h>
#endif
#if OPENHEADERS_HAS_FENV_H
#include <fenv.h>
#endif
#if OPENHEADERS_HAS_FLOAT_H
#include <float.h>
#endif
#if OPENHEADERS_HAS_INTTYPES_H
#include <inttypes.h>
#endif
#if OPENHEADERS_HAS_ISO646_H
#include <iso646.h>
#endif
#if OPENHEADERS_HAS_LIMITS_H
#include <limits.h>
#endif
#if OPENHEADERS_HAS_LOCALE_H
#include <locale.h>
#endif
#if OPENHEADERS_HAS_MATH_H
#include <math.h>
#endif
#if OPENHEADERS_HAS_SETJMP_H
#include <setjmp.h>
#endif
#if OPENHEADERS_HAS_SIGNAL_H
#include <signal.h>
#endif
#if OPENHEADERS_HAS_STDARG_H
#include <stdarg.h>
#endif
#if OPENHEADERS_HAS_STDBOOL_H
#include <stdbool.h>
#endif
#if OPENHEADERS_HAS_STDDEF_H
#include <stddef.h>
#endif
#if OPENHEADERS_HAS_STDINT_H
#include <stdint.h>
#endif
#if OPENHEADERS_HAS_STDIO_H
#include <stdio.h>
#endif
#if OPENHEADERS_HAS_STDLIB_H
#include <stdlib.h>
#endif
#if OPENHEADERS_HAS_STRING_H
#include <string.h>
#endif
#if OPENHEADERS_HAS_TIME_H
#include <time.h>
#endif
#if OPENHEADERS_HAS_UCHAR_H
#include <uchar.h>
#endif
#if OPENHEADERS_HAS_WCHAR_H
#include <wchar.h>
#endif
#if OPENHEADERS_HAS_WCTYPE_H
#include <wctype.h>
#endif

/* These define names or macros that clash with C++. */
#ifndef __cplusplus
#if OPENHEADERS_HAS_COMPLEX_H
#include <complex.h>
#endif
#if OPENHEADERS_HAS_TGMATH_H
#include <tgmath.h>
#endif
#if OPENHEADERS_HAS_STDATOMIC_H
#include <stdatomic.h>
#endif
#if OPENHEADERS_HAS_STDALIGN_H
#include <stdalign.h>
#endif
#if OPENHEADERS_HAS_THREADS_H
#include <threads.h>
#endif
#endif
