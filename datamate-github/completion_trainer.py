import torch
from transformers import Trainer
from dual_gpu_utils import completion_tail

class CompletionTrainer(Trainer):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.model_accepts_loss_kwargs=False

    def compute_loss(self,model,inputs,return_outputs=False,num_items_in_batch=None):
        inputs=dict(inputs);labels=inputs.pop('labels')
        if labels.shape[0]!=1:raise ValueError('Requires batch size 1')
        # Integer suffix works across device boundaries; last logit is ignored.
        keep,targets=completion_tail(labels[0].tolist())
        outputs=model(**inputs,logits_to_keep=keep,use_cache=False)
        targets=torch.tensor(targets,device=outputs.logits.device,dtype=torch.long)
        loss=torch.nn.functional.cross_entropy(outputs.logits[0].float(),targets,ignore_index=-100)
        return (loss,outputs) if return_outputs else loss
