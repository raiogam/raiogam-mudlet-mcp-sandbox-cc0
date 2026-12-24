// SPDX-License-Identifier: Apache-2.0 OR MIT
//
// Open metadata contracts that let the MIT-licensed s&box sources compile without the
// closed "Facepunch.ActionGraphs" package.
//
// This file was written from the names the public MIT sources refer to. Nothing in it comes
// from the closed package. It carries metadata only: there is no graph compiler or runtime
// here, so visual graphs do not run. In O3DE, Script Canvas is the visual language.
//
// The namespace has to match the "using" lines in the imported sources.
namespace Facepunch.ActionGraphs;

/// <summary>Marks a method without side effects.</summary>
public interface IPureAttribute;

/// <summary>Marks a method with side effects.</summary>
public interface IImpureAttribute;

/// <summary>Marks the parameter that receives the object a graph runs on.</summary>
public interface ITargetAttribute;

/// <summary>Marks a parameter edited in an inspector and never wired as an input.</summary>
public interface IPropertyAttribute;

/// <summary>Marks types whose instances are always serialized separately.</summary>
public interface IExposeWhenCachedAttribute;

/// <summary>Describes a method that can be shown as a node.</summary>
public interface INodeAttribute
{
    string Identifier { get; }
    bool DefaultInputSignal => true;
    bool DefaultOutputSignal => true;
    bool InheritAsync => false;
}

// Display metadata.
public interface ITitleAttribute { string Value { get; } }
public interface IDescriptionAttribute { string Value { get; } }
public interface IGroupAttribute { string Value { get; } }
public interface IIconAttribute { string Value { get; } }

/// <summary>Base for the obsolete node attributes that still appear in the sources.</summary>
[AttributeUsage(AttributeTargets.Method)]
public class NodeAttribute(string identifier) : Attribute, INodeAttribute
{
    public string Identifier { get; } = identifier;
}

/// <summary>Placeholder: type exposure tables name this enum. No values are consumed.</summary>
public enum AssignmentKind { Assign }

/// <summary>Names a parameter type that accepts one of several alternatives.</summary>
public abstract class Either
{
    private protected Either() { }

    public static bool IsEitherType(Type type) => type != typeof(Either) && typeof(Either).IsAssignableFrom(type);

    /// <summary>Lists the alternatives, flattening nested ones.</summary>
    public static IReadOnlyList<Type> Unwrap(Type type) =>
        IsEitherType(type) ? [.. type.GetGenericArguments().SelectMany(Unwrap)] : [type];
}

public sealed class Either<T1, T2> : Either;
