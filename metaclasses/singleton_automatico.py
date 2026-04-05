class Singleton(type):
    _instancias = {}

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instancias:
            cls._instancias[cls] = super().__call__(*args, **kwargs)
        return cls._instancias[cls]


class Configuracao(metaclass=Singleton):
    pass


config1 = Configuracao()
config2 = Configuracao()

print(config1.__str__())
print(config2.__str__())
