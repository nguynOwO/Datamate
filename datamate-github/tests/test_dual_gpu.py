import unittest
from types import SimpleNamespace
from dual_gpu_utils import qwen_device_map,completion_tail
class DualGPUTests(unittest.TestCase):
    def test_placement(self):
        m=qwen_device_map(SimpleNamespace(model_type='qwen3',tie_word_embeddings=False,num_hidden_layers=32))
        self.assertEqual(m['model.layers.15'],0);self.assertEqual(m['model.layers.16'],1)
        self.assertEqual(m['model.embed_tokens'],0);self.assertEqual(m['lm_head'],1)
        self.assertEqual(len([k for k in m if k.startswith('model.layers.')]),32)
    def test_shift_and_mask(self):
        labels=[-100,-100,7,8,9,-100]
        keep,targets=completion_tail(labels)
        self.assertEqual(keep,5);self.assertEqual(targets,[7,8,9,-100,-100])
        # Match the standard next-token loss at every supervised position.
        start=len(labels)-keep
        self.assertEqual([(start+i,t) for i,t in enumerate(targets) if t!=-100],[(i-1,t) for i,t in enumerate(labels) if i>0 and t!=-100])
    def test_empty_completion(self):
        with self.assertRaises(ValueError):completion_tail([-100,-100])
