/* SPDX-License-Identifier: Apache-2.0 OR MIT */
#include <OpenHeaders/Detect.h>
#include <OpenHeaders/OpenHeaders.h>

#include <string.h>

static const OpenHeadersEntry s_entries[] = {
#include "Catalog.inl"
};

size_t OpenHeaders_Count(void)
{
    return sizeof(s_entries) / sizeof(s_entries[0]);
}

const OpenHeadersEntry* OpenHeaders_At(size_t index)
{
    return index < OpenHeaders_Count() ? &s_entries[index] : NULL;
}

const OpenHeadersEntry* OpenHeaders_Find(const char* name)
{
    size_t i;
    if (!name || !*name)
    {
        return NULL;
    }
    for (i = 0; i < OpenHeaders_Count(); ++i)
    {
        if (strcmp(s_entries[i].requested, name) == 0 || strcmp(s_entries[i].header, name) == 0)
        {
            return &s_entries[i];
        }
    }
    return NULL;
}
