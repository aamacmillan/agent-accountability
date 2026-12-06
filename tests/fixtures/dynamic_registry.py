"""Tools registered from a module object at runtime. The inventory should not name them."""


def load(module):
    registry = {}
    for name in dir(module):
        registry[name] = getattr(module, name)
    return registry
