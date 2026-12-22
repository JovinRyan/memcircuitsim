
class Circuit:

    def __init__(self, ground="0"):

        self.ground = ground
        self.components = []

    def add(self, component):

        if not hasattr(component, "nodes") or len(component.nodes) != 2:
            raise TypeError("Component must have exactly two terminals.")

        if component.name in [c.name for c in self.components]:
            raise ValueError(f"Duplicate component name: {component.name}")

        self.components.append(component)

    def remove(self, name):

        for component in self.components:

            if component.name == name:
                self.components.remove(component)
                return

        raise ValueError(f"Component not found: {name}")

    def get_component(self, name):

        for component in self.components:

            if component.name == name:
                return component

        raise ValueError(f"Component not found: {name}")

    @property
    def nodes(self):

        nodes = set()

        for component in self.components:
            nodes.update(component.nodes)

        nodes.discard(self.ground)

        return sorted(nodes)

    def __repr__(self):

        return (
            f"Circuit("
            f"components={len(self.components)}, "
            f"nodes={len(self.nodes)}, "
            f"ground='{self.ground}')"
        )
