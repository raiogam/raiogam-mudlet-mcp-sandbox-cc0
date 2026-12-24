/* SPDX-License-Identifier: Apache-2.0 OR MIT */
#include <OpenHeaders/OpenHeaders.h>
#include <OpenHeaders/Posix.h>
#include <OpenHeaders/StandardC.h>
#include <OpenHeaders/WindowsApi.h>

int main(int argc, char** argv)
{
    static const char* kinds[] = { "std", "posix", "win", "open", "gpl", "vendor", "none" };
    size_t found[7] = { 0 }, total[7] = { 0 }, i;
    int failures = 0;
    for (i = 0; i < OpenHeaders_Count(); ++i)
    {
        const OpenHeadersEntry* entry = OpenHeaders_At(i);
        ++total[entry->kind];
        found[entry->kind] += entry->available != 0;
        failures += entry->kind == OPENHEADERS_KIND_STD && !entry->available && strcmp(entry->header, "threads.h") != 0;
        if (argc > 1 && strcmp(argv[1], "--list") == 0)
        {
            printf("%-4s %-7s %-36s %s\n", entry->available ? "yes" : "", kinds[entry->kind], entry->requested, entry->note);
        }
    }
    for (i = 0; i < 7; ++i)
    {
        printf("%-7s %3zu of %3zu available\n", kinds[i], found[i], total[i]);
    }
    failures += OpenHeaders_At(OpenHeaders_Count()) != NULL;
    failures += OpenHeaders_Find("no/such.h") != NULL || OpenHeaders_Find("") != NULL || OpenHeaders_Find(NULL) != NULL;
    failures += strcmp(OpenHeaders_Find("flac.h")->header, "FLAC/all.h") != 0;
    printf(failures ? "%d failures\n" : "Header catalog passed\n", failures);
    return failures != 0;
}
