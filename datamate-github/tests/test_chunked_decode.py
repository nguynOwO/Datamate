import unittest
import numpy as np
from contextlib import nullcontext
from types import SimpleNamespace
from llm_experiment import chunked_greedy

class Tensor:
    def __init__(self,a):self.a=np.array(a)
    @property
    def shape(self):return self.a.shape
    def __getitem__(self,k):return Tensor(self.a[k])
    def argmax(self,dim,keepdim):return Tensor(np.argmax(self.a,axis=dim,keepdims=keepdim))
    def item(self):return self.a.item()
    def new_ones(self,shape):return Tensor(np.ones(shape,dtype=int))
class Torch:
    inference_mode=staticmethod(nullcontext)
    @staticmethod
    def cat(xs,dim):return Tensor(np.concatenate([x.a for x in xs],axis=dim))
class Model:
    def __init__(self):self.calls=[]
    def __call__(self,**k):
        previous=k['past_key_values'] or []
        current=k['input_ids'].a[0].tolist()
        assert k['attention_mask'].shape[1]==len(previous)+len(current)
        assert k['logits_to_keep']==1 and k['use_cache']
        self.calls.append(current)
        logits=np.zeros((1,1,16));logits[0,0,current[-1]+1]=1
        return SimpleNamespace(past_key_values=previous+current,logits=Tensor(logits))
class ChunkedDecodeTests(unittest.TestCase):
    def test_chunked_prefill_preserves_tokens_and_greedy_output(self):
        ids=Tensor([[1,2,3,4,5]]);mask=Tensor([[1,1,1,1,1]])
        small=Model();full=Model()
        a=chunked_greedy(small,ids,mask,Torch,8,chunk_size=2)
        b=chunked_greedy(full,ids,mask,Torch,[8],chunk_size=100)
        self.assertEqual(a,[6,7]);self.assertEqual(a,b)
        self.assertEqual(small.calls[:3],[[1,2],[3,4],[5]])
    def test_generation_bound_and_immediate_eos(self):
        ids=Tensor([[1,2]]);mask=Tensor([[1,1]])
        self.assertEqual(chunked_greedy(Model(),ids,mask,Torch,3),[])
        self.assertEqual(chunked_greedy(Model(),ids,mask,Torch,15,max_new_tokens=1),[3])
