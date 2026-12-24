from dataclasses import dataclass,asdict
from datetime import datetime,timezone
from typing import Optional
import uuid

@dataclass
class AgentMessage:
    #id du message 
    message_id:str
    timestamp:str
    
    #communication entre agents
    sender:str
    receiver:str
    
    #informations sur l'incident 
    incident:bool
    incident_type:Optional[str]
    severity:Optional[str]
    
    #diagnostic de l'agent
    observation:str
    cause_probable:Optional[str]
    confiance:float
    
    #Remediation
    action_proposee:Optional[str]
    
    #suivi de lacommunication 
    status:str="new"
    
    def to_dict(self):
        return asdict(self)
    
def create_message(sender:str,receiver:str,incident:bool,observation:str,incident_type:Optional[str]=None,
    severity: Optional[str] = None,
    cause_probable: Optional[str] = None,
    confiance: float = 1.0,
    action_proposee: Optional[str] = None,
    status: str = "new") -> AgentMessage:
    if not 0.0<=confiance  <= 1.0:
        raise ValueError("La confiance doit être comprise entre 0 et 1.")
    return AgentMessage(
        message_id=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc).isoformat(),
        sender=sender,
        receiver=receiver,
        incident=incident,
        incident_type=incident_type,
        severity=severity,
        observation=observation,
        cause_probable=cause_probable,
        confiance=confiance,
        action_proposee=action_proposee,
        status=status
    )
