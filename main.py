from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Annotated, Generic, TypeVar
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlmodel import Field, SQLModel, Session, create_engine, select
from datetime import datetime


"""
Campaigns
- campaign_id
- name
- due_date
- created_at


pieces
- piece_id
- campaign_id
- name
- content
- content_type 
- created_at
"""

class CampaignBase(SQLModel):
    name : str
    due_date : datetime | None = None


class Campaign(CampaignBase, table=True):
    id : int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), nullable=True, index=True)
    updated_at: datetime = Field(default_factory=datetime.utcnow, sa_column_kwargs={"server_onupdate": "CURRENT_TIMESTAMP"})
    
T = TypeVar('T')
class CustomResponse(BaseModel, Generic[T]):
    data: T 

sqlite_file_name = "databease.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"

connect_args = {"check_same_thread": False}
engine = create_engine(sqlite_url, connect_args=connect_args)


def create_db_and_tables():
    SQLModel.metadata.create_all(engine)

def get_session():
    with Session(engine) as session: 
        yield session

SessionDep = Annotated[Session, Depends(get_session)]

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    with Session(engine) as session:
        if not session.exec(select(Campaign)).first():
            session.add_all([
                Campaign(name="Summer Launch", due_date=datetime.now(timezone.utc)),
                Campaign(name="Black Friday", due_date=datetime.now(timezone.utc))
            ])
            session.commit()
    yield

app = FastAPI(root_path="/api/v1", lifespan=lifespan)

 
@app.get("/")
async def root():
    return {
        "message": "Hello World!"
    }

@app.get("/campaigns", response_model=CustomResponse[list[Campaign]])
async def read_campaigns(session: SessionDep):
    data = session.exec(select(Campaign)).all()
    return {"data": data}

@app.get("/campaign/{id}", response_model=CustomResponse[Campaign])
async def read_campaign(id: int, session: SessionDep):
    data = session.get(Campaign, id)
    if not data:
        raise HTTPException(status_code=404)
    return {"data": data}

@app.post("/campaigns", status_code=201, response_model=CustomResponse[Campaign])
async def create_campaigns(campaign: CampaignBase, session: SessionDep):
    db_campaign = Campaign.model_validate(campaign)
    session.add(db_campaign)
    session.commit()
    session.refresh(db_campaign)
    return {"data": db_campaign}

@app.put("/campaign/{id}", response_model=CustomResponse[Campaign])
async def update_campaign(id: int, campaign: CampaignBase, session: SessionDep):
    data = session.get(Campaign, id)
    if not data:
        raise HTTPException(status_code=404)
    data.name = campaign.name
    data.due_date = campaign.due_date
    session.add(data)
    session.commit()
    session.refresh(data)
    return {"data": data}

@app.delete("/campaigns/{id}", status_code=204)
async def delete_campaign(id: int, session: SessionDep):
    data = session.get(Campaign, id)
    if not data:
        raise HTTPException(status_code=404)
    session.delete(data)
    session.commit()

