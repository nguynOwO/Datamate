def qwen_device_map(config):
    if config.model_type != 'qwen3' or config.tie_word_embeddings:
        raise ValueError('This device map requires Qwen3 with untied embeddings')
    n=config.num_hidden_layers
    if n<2:raise ValueError('Need at least two decoder layers')
    return {'model.embed_tokens':0,'model.rotary_emb':0,'model.norm':1,'lm_head':1,
            **{f'model.layers.{i}':0 if i<n//2 else 1 for i in range(n)}}

def completion_tail(labels):
    positions=[i for i,v in enumerate(labels) if i>0 and v!=-100]
    if not positions:raise ValueError('No supervised completion tokens')
    first=positions[0]
    return len(labels)-first+1,labels[first:]+[-100]
