/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* Every Unix system header the machine has. Empty on Windows. Defines many names: include it in .c or .cpp files only. */
#pragma once

#include <OpenHeaders/Detect.h>

#if !defined(_WIN32)

#if OPENHEADERS_HAS_AIO_H
#include <aio.h>
#endif
#if OPENHEADERS_HAS_ALLOCA_H
#include <alloca.h>
#endif
#if OPENHEADERS_HAS_ARGP_H
#include <argp.h>
#endif
#if OPENHEADERS_HAS_ARPA_INET_H
#include <arpa/inet.h>
#endif
#if OPENHEADERS_HAS_CPIO_H
#include <cpio.h>
#endif
#if OPENHEADERS_HAS_DIRENT_H
#include <dirent.h>
#endif
#if OPENHEADERS_HAS_DLFCN_H
#include <dlfcn.h>
#endif
#if OPENHEADERS_HAS_FCNTL_H
#include <fcntl.h>
#endif
#if OPENHEADERS_HAS_FMTMSG_H
#include <fmtmsg.h>
#endif
#if OPENHEADERS_HAS_FNMATCH_H
#include <fnmatch.h>
#endif
#if OPENHEADERS_HAS_FTW_H
#include <ftw.h>
#endif
#if OPENHEADERS_HAS_GETOPT_H
#include <getopt.h>
#endif
#if OPENHEADERS_HAS_GLOB_H
#include <glob.h>
#endif
#if OPENHEADERS_HAS_GRP_H
#include <grp.h>
#endif
#if OPENHEADERS_HAS_ICONV_H
#include <iconv.h>
#endif
#if OPENHEADERS_HAS_LANGINFO_H
#include <langinfo.h>
#endif
#if OPENHEADERS_HAS_LIBGEN_H
#include <libgen.h>
#endif
#if OPENHEADERS_HAS_MALLOC_H
#include <malloc.h>
#endif
#if OPENHEADERS_HAS_MEMORY_H
#include <memory.h>
#endif
#if OPENHEADERS_HAS_MONETARY_H
#include <monetary.h>
#endif
#if OPENHEADERS_HAS_MQUEUE_H
#include <mqueue.h>
#endif
#if OPENHEADERS_HAS_NET_IF_H
#include <net/if.h>
#endif
#if OPENHEADERS_HAS_NETDB_H
#include <netdb.h>
#endif
#if OPENHEADERS_HAS_NETINET_IN_H
#include <netinet/in.h>
#endif
#if OPENHEADERS_HAS_NETINET_TCP_H
#include <netinet/tcp.h>
#endif
#if OPENHEADERS_HAS_NL_TYPES_H
#include <nl_types.h>
#endif
#if OPENHEADERS_HAS_POLL_H
#include <poll.h>
#endif
#if OPENHEADERS_HAS_PTHREAD_H
#include <pthread.h>
#endif
#if OPENHEADERS_HAS_PWD_H
#include <pwd.h>
#endif
#if OPENHEADERS_HAS_REGEX_H
#include <regex.h>
#endif
#if OPENHEADERS_HAS_SCHED_H
#include <sched.h>
#endif
#if OPENHEADERS_HAS_SEARCH_H
#include <search.h>
#endif
#if OPENHEADERS_HAS_SEMAPHORE_H
#include <semaphore.h>
#endif
#if OPENHEADERS_HAS_SPAWN_H
#include <spawn.h>
#endif
#if OPENHEADERS_HAS_STRINGS_H
#include <strings.h>
#endif
#if OPENHEADERS_HAS_SYS_IPC_H
#include <sys/ipc.h>
#endif
#if OPENHEADERS_HAS_SYS_MMAN_H
#include <sys/mman.h>
#endif
#if OPENHEADERS_HAS_SYS_MSG_H
#include <sys/msg.h>
#endif
#if OPENHEADERS_HAS_SYS_RESOURCE_H
#include <sys/resource.h>
#endif
#if OPENHEADERS_HAS_SYS_SELECT_H
#include <sys/select.h>
#endif
#if OPENHEADERS_HAS_SYS_SEM_H
#include <sys/sem.h>
#endif
#if OPENHEADERS_HAS_SYS_SHM_H
#include <sys/shm.h>
#endif
#if OPENHEADERS_HAS_SYS_SOCKET_H
#include <sys/socket.h>
#endif
#if OPENHEADERS_HAS_SYS_STAT_H
#include <sys/stat.h>
#endif
#if OPENHEADERS_HAS_SYS_STATVFS_H
#include <sys/statvfs.h>
#endif
#if OPENHEADERS_HAS_SYS_TIME_H
#include <sys/time.h>
#endif
#if OPENHEADERS_HAS_SYS_TIMES_H
#include <sys/times.h>
#endif
#if OPENHEADERS_HAS_SYS_TYPES_H
#include <sys/types.h>
#endif
#if OPENHEADERS_HAS_SYS_UIO_H
#include <sys/uio.h>
#endif
#if OPENHEADERS_HAS_SYS_UN_H
#include <sys/un.h>
#endif
#if OPENHEADERS_HAS_SYS_UTSNAME_H
#include <sys/utsname.h>
#endif
#if OPENHEADERS_HAS_SYS_WAIT_H
#include <sys/wait.h>
#endif
#if OPENHEADERS_HAS_SYSLOG_H
#include <syslog.h>
#endif
#if OPENHEADERS_HAS_TAR_H
#include <tar.h>
#endif
#if OPENHEADERS_HAS_TERMIOS_H
#include <termios.h>
#endif
#if OPENHEADERS_HAS_ULIMIT_H
#include <ulimit.h>
#endif
#if OPENHEADERS_HAS_UNISTD_H
#include <unistd.h>
#endif
#if OPENHEADERS_HAS_UTIME_H
#include <utime.h>
#endif
#if OPENHEADERS_HAS_UTMPX_H
#include <utmpx.h>
#endif
#if OPENHEADERS_HAS_WORDEXP_H
#include <wordexp.h>
#endif
#if OPENHEADERS_HAS_NETINET_IP_H
#include <netinet/ip.h>
#endif
#endif
