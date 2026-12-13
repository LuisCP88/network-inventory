# ============================================================================
# Network Inventory Platform - AWS infrastructure (capa gratuita)
#
# Qué crea:
#   - VPC propia (10.0.0.0/16) con una subred pública
#   - Internet Gateway + tabla de rutas (salida a internet)
#   - Security Group: 443 abierto al mundo (futuro HTTPS),
#     22/8000/9090/3000 solo desde la IP del HomeLab
#   - EC2 t3.micro con Docker instalado (user_data)
#   - IAM role mínimo (SSM, para administrar sin abrir SSH si se quiere)
#
# Uso:
#   terraform init
#   terraform plan  -var="home_ip_cidr=TU_IP_PUBLICA/32"
#   terraform apply -var="home_ip_cidr=TU_IP_PUBLICA/32"
#
# OJO: la capa gratuita cubre 750h/mes de t3.micro el primer año.
# Haz `terraform destroy` cuando no lo estés usando para evitar sustos.
# ============================================================================

terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

# --- Red (VPC) ---------------------------------------------------------------

resource "aws_vpc" "main" {
  cidr_block           = "10.0.0.0/16"
  enable_dns_hostnames = true

  tags = { Name = "network-inventory-vpc" }
}

resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.main.id
  cidr_block              = "10.0.1.0/24"
  map_public_ip_on_launch = true

  tags = { Name = "network-inventory-public" }
}

resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id

  tags = { Name = "network-inventory-igw" }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }

  tags = { Name = "network-inventory-public-rt" }
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}

# --- Firewall (Security Group) -----------------------------------------------

resource "aws_security_group" "api" {
  name        = "network-inventory-sg"
  description = "Acceso a la API y administracion restringido"
  vpc_id      = aws_vpc.main.id

  # Futuro HTTPS publico (reverse proxy / ALB)
  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  # Hasta que haya HTTPS, la API solo es accesible desde tu IP
  ingress {
    description = "API (temporal, restringida)"
    from_port   = 8000
    to_port     = 8000
    protocol    = "tcp"
    cidr_blocks = [var.home_ip_cidr]
  }

  # Dashboard de Grafana, solo desde tu IP
  ingress {
    description = "Grafana dashboard"
    from_port   = 3000
    to_port     = 3000
    protocol    = "tcp"
    cidr_blocks = [var.home_ip_cidr]
  }

  # Administracion: solo desde tu IP (hasta montar WireGuard)
  ingress {
    description = "SSH"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [var.home_ip_cidr]
  }

  # Salida libre (updates, pull de imagenes, etc.)
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = "network-inventory-sg" }
}

# --- IAM (permisos minimos) ---------------------------------------------------
# Rol para poder administrar la instancia con AWS Systems Manager (SSM)
# sin necesidad de abrir el puerto 22 a internet.

resource "aws_iam_role" "ec2" {
  name = "network-inventory-ec2-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.ec2.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "ec2" {
  name = "network-inventory-ec2-profile"
  role = aws_iam_role.ec2.name
}

# --- AMI: ultima Amazon Linux 2023 -------------------------------------------

data "aws_ami" "al2023" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-x86_64"]
  }
}

# --- Servidor (EC2) -----------------------------------------------------------

resource "aws_instance" "api" {
  # t3.micro esta en capa gratuita en la mayoria de regiones;
  # si tu region no lo tiene, cambia a "t2.micro"
  instance_type          = "t3.micro"
  ami                    = data.aws_ami.al2023.id
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.api.id]
  iam_instance_profile   = aws_iam_instance_profile.ec2.name

  user_data = <<-EOF
    #!/bin/bash
    dnf install -y docker
    systemctl enable --now docker
    usermod -aG docker ec2-user
    # Plugin de docker compose
    mkdir -p /usr/libexec/docker/cli-plugins
    curl -sSL https://github.com/docker/compose/releases/latest/download/docker-compose-linux-x86_64 \
      -o /usr/libexec/docker/cli-plugins/docker-compose
    chmod +x /usr/libexec/docker/cli-plugins/docker-compose
  EOF

  # La AMI mas reciente solo se usa al crear la instancia. Ignorar sus cambios
  # evita que una nueva version de Amazon Linux destruya y reemplace el servidor.
  lifecycle {
    ignore_changes = [ami]
  }

  tags = { Name = "network-inventory-api" }
}
