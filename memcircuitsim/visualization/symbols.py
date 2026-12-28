import schemdraw.elements as elm

from memcircuitsim.components import (
    Capacitor,
    CurrentSource,
    Inductor,
    Memristor,
    Resistor,
    VoltageGate,
    VoltageSource,
)


def get_symbol(component):
    """Return a Schemdraw symbol and label for a component.

    The symbol is oriented from the component's first terminal to its
    second terminal.

    Parameters
    ----------
    component : Component
        Circuit component to represent.

    Returns
    -------
    tuple
        Schemdraw element and its text label.

    Raises
    ------
    TypeError
        If the component type has no schematic representation.
    """
    if isinstance(component, Resistor):
        symbol = elm.Resistor()
        value = f"{component.resistance:g} Ω"

    elif isinstance(component, Capacitor):
        symbol = elm.Capacitor()
        value = f"{component.capacitance:g} F"

    elif isinstance(component, Inductor):
        symbol = elm.Inductor()
        value = f"{component.inductance:g} H"

    elif isinstance(component, VoltageSource):
        symbol = elm.SourceV()
        source = component.voltage_source
        value = (
            f"{source:g} V"
            if isinstance(source, (int, float))
            else "V(t)"
        )

    elif isinstance(component, CurrentSource):
        symbol = elm.SourceI()
        source = component.current_source
        value = (
            f"{source:g} A"
            if isinstance(source, (int, float))
            else "I(t)"
        )

    elif isinstance(component, VoltageGate):
        symbol = elm.Resistor()
        value = (
            f"Vₜ={component.V_threshold:g} V, "
            f"R={component.resistance:g} Ω"
        )

    elif isinstance(component, Memristor):
        symbol = elm.Resistor()
        value = "Memristor"

    else:
        raise TypeError(
            f"No schematic symbol defined for "
            f"{type(component).__name__}."
        )

    label = f"{component.name}\n{value}"

    return symbol, label