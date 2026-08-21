import unittest
from engine.physics_engine import PhysicsEngine, Object

class TestPhysicsEngine(unittest.TestCase):
    def test_collision_detection(self):
        engine = PhysicsEngine()
        obj1 = Object(mass=1, position=(0, 0, 0))
        obj2 = Object(mass=1, position=(1, 0, 0))
        engine.add_object(obj1)
        engine.add_object(obj2)
        engine.update(1)
        self.assertTrue(engine.detect_collision(obj1, obj2))

    def test_rigid_body_dynamics(self):
        engine = PhysicsEngine()
        obj = Object(mass=1, position=(0, 0, 0), velocity=(1, 0, 0))
        engine.add_object(obj)
        engine.update(1)
        self.assertEqual(obj.position, (1, 0, 0))

if __name__ == '__main__':
    unittest.main()
