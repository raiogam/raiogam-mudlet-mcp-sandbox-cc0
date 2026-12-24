// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Collections.Concurrent;
using System.Globalization;
using System.Numerics;
using System.Reflection;

namespace OpenCry;

/// <summary>A script member shown in the Inspector: [Exposed], or any attribute named PropertyAttribute.</summary>
internal sealed class ExposedMember
{
    private readonly MemberInfo _member;
    private ExposedMember(MemberInfo member) => _member = member;

    public string Name => _member.Name;
    public Type Type => _member is PropertyInfo p ? p.PropertyType : ((FieldInfo)_member).FieldType;
    public object? Get(object target) => _member is PropertyInfo p ? p.GetValue(target) : ((FieldInfo)_member).GetValue(target);

    public void Set(object target, object? value)
    {
        if (_member is PropertyInfo p) p.SetValue(target, value);
        else ((FieldInfo)_member).SetValue(target, value);
    }

    public static ExposedMember? Find(Type type, string name) => All(type).FirstOrDefault(m => m.Name == name);

    public static IEnumerable<ExposedMember> All(Type type)
    {
        for (var t = type; t is not null && t != typeof(Behaviour); t = t.BaseType)
        {
            const BindingFlags flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;
            foreach (var member in t.GetMembers(flags))
            {
                if (member is not FieldInfo && member is not PropertyInfo { CanRead: true, CanWrite: true }) continue;
                if (member.CustomAttributes.Any(a => a.AttributeType == typeof(ExposedAttribute) || a.AttributeType.Name == "PropertyAttribute"))
                    yield return new ExposedMember(member);
            }
        }
    }
}

/// <summary>Converts property values to and from the text stored in O3DE prefabs.</summary>
public static class PropertyText
{
    private static readonly CultureInfo Culture = CultureInfo.InvariantCulture;
    private static readonly ConcurrentDictionary<Type, (Func<string, object> Parse, Func<object, string> Format)> Custom = [];

    public static void Register<T>(Func<string, T> parse, Func<T, string> format) where T : notnull =>
        Custom[typeof(T)] = (text => parse(text), value => format((T)value));

    public static object? Parse(Type type, string text)
    {
        if (Nullable.GetUnderlyingType(type) is { } inner) return text.Length == 0 ? null : Parse(inner, text);
        if (Custom.TryGetValue(type, out var custom)) return custom.Parse(text);
        if (type == typeof(string)) return text;
        if (type.IsEnum) return Enum.Parse(type, text, ignoreCase: true);
        if (type == typeof(Entity)) return new Entity(ulong.Parse(text, Culture));
        if (type == typeof(Guid)) return Guid.Parse(text);
        if (type == typeof(Vector2)) { var f = Floats(text, 2); return new Vector2(f[0], f[1]); }
        if (type == typeof(Vector3)) { var f = Floats(text, 3); return new Vector3(f[0], f[1], f[2]); }
        if (type == typeof(Quaternion)) { var f = Floats(text, 4); return new Quaternion(f[0], f[1], f[2], f[3]); }
        if (typeof(IConvertible).IsAssignableFrom(type)) return Convert.ChangeType(text, type, Culture);
        throw new NotSupportedException($"{type.Name} cannot be edited as text.");
    }

    public static string Format(object? value) => value switch
    {
        null => "",
        _ when Custom.TryGetValue(value.GetType(), out var custom) => custom.Format(value),
        Entity e => e.Id.ToString(Culture),
        Vector2 v => Join(v.X, v.Y),
        Vector3 v => Join(v.X, v.Y, v.Z),
        Quaternion q => Join(q.X, q.Y, q.Z, q.W),
        IFormattable f => f.ToString(null, Culture),
        _ => value.ToString() ?? "",
    };

    public static string Join(params ReadOnlySpan<float> values)
    {
        var parts = new string[values.Length];
        for (var i = 0; i < parts.Length; i++) parts[i] = values[i].ToString("R", Culture);
        return string.Join(',', parts);
    }

    public static float[] Floats(string text, int count)
    {
        var values = text.Split([',', ' '], StringSplitOptions.RemoveEmptyEntries).Select(p => float.Parse(p, Culture)).ToArray();
        return values.Length == count ? values : throw new FormatException($"Expected {count} numbers in '{text}'.");
    }
}
