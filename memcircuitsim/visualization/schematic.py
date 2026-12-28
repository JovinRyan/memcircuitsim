
import schemdraw
import schemdraw.elements as elm

from .layout import (
    get_node_positions,
    get_parallel_offsets,
)
from .symbols import get_symbol


def draw_circuit(
    circuit,
    layout=None,
    show_node_labels=False,
    show_component_labels=True,
    show_values=True,
    show_ground=True,
):
    """Draw a circuit using Schemdraw.

    Parameters
    ----------
    circuit : Circuit
        Circuit to draw.
    layout : dict, optional
        Mapping of node names to (x, y) drawing coordinates.
    show_node_labels : bool, optional
        Whether to display node names.
    show_component_labels : bool, optional
        Whether to display component names.
    show_values : bool, optional
        Whether to include component parameter values in labels.
    show_ground : bool, optional
        Whether to draw the ground symbol.

    Returns
    -------
    schemdraw.Drawing
        Schemdraw drawing.
    """
    drawing = schemdraw.Drawing(show=False)

    positions = get_node_positions(circuit, layout)

    nodes = set(positions)
    ground = circuit.ground

    # Detect a three-component series loop with a shared ground.
    # This allows the ground connection to be drawn as a continuous
    # bottom wire rather than as two overlapping diagonal branches.

    non_ground_nodes = nodes - {ground}

    series_loop = (
        len(circuit.components) == 3
        and len(non_ground_nodes) == 2
        and all(
            sum(node in component.nodes for component in circuit.components) == 2
            for node in nodes
        )
    )

    if series_loop:
        left_node, right_node = sorted(
            non_ground_nodes,
            key=lambda node: positions[node][0],
        )

        left_x = positions[left_node][0]
        right_x = positions[right_node][0]
        ground_y = positions[ground][1]
        top_y = (
            positions[left_node][1] + positions[right_node][1]
        ) / 2

        if left_x == right_x or top_y == ground_y:
            series_loop = False

    if series_loop:
        # Identify the three component branches.

        branches = {}

        for component in circuit.components:
            node1, node2 = component.nodes

            if left_node in (node1, node2) and ground in (node1, node2):
                branches[left_node] = component

            elif right_node in (node1, node2) and ground in (node1, node2):
                branches[right_node] = component

            elif left_node in (node1, node2) and right_node in (node1, node2):
                branches["top"] = component

        if len(branches) != 3:
            series_loop = False

    if series_loop:
        # Component terminal positions.
        # The ground terminal of the right branch is routed separately
        # and connected to the actual ground node with a wire.

        component_positions = {
            left_node: (
                (left_x, ground_y),
                (left_x, top_y),
            ),
            right_node: (
                (right_x, top_y),
                (right_x, ground_y),
            ),
            "top": (
                (left_x, top_y),
                (right_x, top_y),
            ),
        }

        for branch, component in branches.items():
            start, end = component_positions[branch]

            # Preserve the component's terminal orientation.

            if component.nodes[0] in (ground, left_node, right_node):
                if branch == left_node and component.nodes[0] == left_node:
                    start, end = end, start

                elif branch == right_node and component.nodes[0] == ground:
                    start, end = end, start

                elif branch == "top" and component.nodes[0] == right_node:
                    start, end = end, start

            symbol, label = get_symbol(component)

            symbol.at(start).to(end)

            if show_component_labels:
                if not show_values:
                    label = component.name

                symbol.label(label, loc="top")

            drawing.add(symbol)

        # Close the loop with a wire along the bottom.

        drawing.add(
            elm.Line().at((right_x, ground_y)).to(
                (left_x, ground_y)
            )
        )

        # Draw node dots and labels.

        node_positions = {
            left_node: (left_x, top_y),
            right_node: (right_x, top_y),
            ground: (left_x, ground_y),
        }

        for node, position in node_positions.items():
            drawing.add(elm.Dot().at(position))

            if show_node_labels:
                if node != ground or not show_ground:
                    drawing.add(
                        elm.Label().at(position).label(
                            node,
                            loc="right",
                        )
                    )

        if show_ground:
            drawing.add(
                elm.Ground().at(node_positions[ground])
            )

        return drawing

    # General fallback for circuits that do not match the
    # three-component series-loop topology.

    offsets = get_parallel_offsets(circuit)

    node_connections = {
        node: 0
        for node in positions
    }

    for component in circuit.components:
        node1, node2 = component.nodes
        node_connections[node1] += 1
        node_connections[node2] += 1

    for component in circuit.components:
        node1, node2 = component.nodes

        x1, y1 = positions[node1]
        x2, y2 = positions[node2]

        dx = x2 - x1
        dy = y2 - y1
        length = (dx**2 + dy**2) ** 0.5

        if length == 0:
            raise ValueError(
                f"Nodes {node1!r} and {node2!r} have the same "
                "drawing coordinates."
            )

        perpendicular_x = -dy / length
        perpendicular_y = dx / length

        offset = offsets[component.name]

        start = (
            x1 + perpendicular_x * offset,
            y1 + perpendicular_y * offset,
        )
        end = (
            x2 + perpendicular_x * offset,
            y2 + perpendicular_y * offset,
        )

        if offset != 0:
            drawing.add(elm.Line().at((x1, y1)).to(start))
            drawing.add(elm.Line().at(end).to((x2, y2)))

        symbol, label = get_symbol(component)

        symbol.at(start).to(end)

        if show_component_labels:
            if not show_values:
                label = component.name

            symbol.label(label, loc="top")

        drawing.add(symbol)

    for node, position in positions.items():
        if node_connections[node] > 1 or node == ground:
            drawing.add(elm.Dot().at(position))

        if show_node_labels:
            if node != ground or not show_ground:
                drawing.add(
                    elm.Label().at(position).label(
                        node,
                        loc="right",
                    )
                )

    if show_ground:
        drawing.add(
            elm.Ground().at(positions[ground])
        )

    return drawing
