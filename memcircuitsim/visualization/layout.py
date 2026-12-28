import math

def get_node_positions(circuit, positions=None):
    """Get drawing coordinates for every circuit node.

    Parameters
    ----------
    circuit : Circuit
        Circuit to lay out.
    positions : dict, optional
        Mapping of node names to (x, y) coordinates. Ground is included
        in the mapping when it is part of the circuit.

    Returns
    -------
    dict
        Mapping of node names to drawing coordinates.

    Raises
    ------
    ValueError
        If supplied positions do not include every circuit node.
    """
    nodes = set(circuit.nodes)
    nodes.add(circuit.ground)

    if positions is not None:
        missing_nodes = nodes.difference(positions)

        if missing_nodes:
            missing = ", ".join(sorted(missing_nodes))
            raise ValueError(
                f"Missing drawing positions for nodes: {missing}"
            )

        return {
            node: tuple(positions[node])
            for node in nodes
        }

    ordered_nodes = sorted(nodes)

    if len(ordered_nodes) == 1:
        return {ordered_nodes[0]: (0.0, 0.0)}

    radius = max(2.0, len(ordered_nodes) / math.pi)

    return {
        node: (
            radius * math.cos(2 * math.pi * index / len(ordered_nodes)),
            radius * math.sin(2 * math.pi * index / len(ordered_nodes)),
        )
        for index, node in enumerate(ordered_nodes)
    }


def get_parallel_offsets(circuit, spacing=0.6):
    """Assign an offset to each component between the same pair of nodes.

    Parameters
    ----------
    circuit : Circuit
        Circuit containing the components.
    spacing : float, optional
        Perpendicular spacing between parallel components, in drawing units.

    Returns
    -------
    dict
        Mapping of component names to perpendicular offsets.
    """
    groups = {}

    for component in circuit.components:
        node1, node2 = component.nodes
        key = frozenset((node1, node2))
        groups.setdefault(key, []).append(component)

    offsets = {}

    for components in groups.values():
        count = len(components)

        for index, component in enumerate(components):
            offsets[component.name] = (
                index - (count - 1) / 2
            ) * spacing

    return offsets