// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Reflection;

namespace OpenCry;

/// <summary>
/// Moves the state of a live script onto a new version of its class. Fields are matched by declaring
/// class, name and type. A value that belongs to the old code (its types or delegates) is dropped,
/// because keeping it would run old code and stop the old assembly from unloading.
/// </summary>
internal static class StateTransfer
{
    private const BindingFlags Flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;

    public static void Copy(Behaviour old, Behaviour fresh, IReadOnlyDictionary<Behaviour, Behaviour> replacements)
    {
        for (var target = fresh.GetType(); target is not null && target != typeof(object); target = target.BaseType)
        {
            var source = old.GetType();
            while (source is not null && source.FullName != target.FullName) source = source.BaseType;
            if (source is null) continue;

            foreach (var field in target.GetFields(Flags))
            {
                if (source.GetField(field.Name, Flags) is not { } from) continue;
                var value = from.GetValue(old);
                if (value is Behaviour other)
                {
                    if (!replacements.TryGetValue(other, out var mapped)) continue;
                    value = mapped;
                }
                else if (value is Enum && value.GetType().IsCollectible && field.FieldType.IsEnum)
                {
                    if (value.GetType().FullName != field.FieldType.FullName || !Enum.TryParse(field.FieldType, value.ToString(), out value)) continue;
                }
                else if (value is Delegate || value is not null && HoldsOldCode(value))
                {
                    continue;
                }
                if (value is null ? !field.FieldType.IsValueType : field.FieldType.IsInstanceOfType(value)) field.SetValue(fresh, value);
            }
        }
    }

    private static bool HoldsOldCode(object value)
    {
        if (value.GetType().IsCollectible) return true;
        // A collection typed as object or an interface can still contain old instances.
        return value is System.Collections.IEnumerable items and not string && !IsPlain(value.GetType())
            && items.Cast<object?>().Any(item => item is Behaviour or Delegate || item is not null && item.GetType().IsCollectible);
    }

    private static bool IsPlain(Type type) => type.IsArray && type.GetElementType()!.IsPrimitive;
}
