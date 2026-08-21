class Object:
    def __init__(self, mass, position, velocity):
        self.mass = mass
        self.position = position
        self.velocity = velocity

    def apply_force(self, force):
        self.velocity += force / self.mass

    def update_position(self, dt):
        self.position += self.velocity * dt
